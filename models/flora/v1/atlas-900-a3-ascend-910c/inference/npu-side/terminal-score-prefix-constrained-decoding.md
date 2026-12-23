---
type: Experience
kind: optimization
id: flora/v1/atlas-900-a3-ascend-910c/inference/npu-side/terminal-score-prefix-constrained-decoding
title: Rewarder terminal 用 score-prefix 只解一个数字 token，单集 job_s 2.05→1.50 s
summary: terminal 输出格式固定为 Score 加 1–5 一个数字；把 Score 前缀拼入 prompt 并把 lm_head 收窄到五个数字，20 集同口径 job_s 2.05→1.50 s、整数分 20/20 相同；300 集 296/300 同分，但概率并非 full-vocab 等价。
model: flora
version: v1
target: atlas-900-a3-ascend-910c
stage: inference
side: npu-side
category: performance
status: verified
tags: [rewarder, terminal, score-prefix, constrained-decoding, greedy, lm-head]
stack_npu: Ascend 910_9392 (A3 / 910C; 20ep A/B 1 die, 300ep 4x1 die data parallel)
stack_os: Ubuntu 22.04 aarch64
stack_python: "3.11.14"
stack_cann: 8.5.0
stack_driver: 26.0.rc1
stack_torch: "2.11.0"
stack_torch_npu: "2.11.0"
stack_framework: Transformers 5.22.1
updated: 2026-12-23
---

## Context

- 场景：Flora Rewarder terminal 终局评分，输出必须是一个 1–5 的整数分。自由生成路径会按变长 token 序列解码，随后再抽取 `Score: N`。
- 目标：在保持评分格式和整数分语义的前提下，减少 terminal 的生成 token 数与解码时间；dense 的过程奖励、rubric 的长思考输出不在本条范围。
- 原始 20 集 bf16、单 die、FLA 基线的每集 `job_s` 均值约 2.05 s，其中 `generate_s` 约 1.99 s。

## Analysis

- terminal 的目标输出结构固定为 `"Score: "` 加一个 1–5 数字。可以把固定前缀放进输入，让模型只生成末尾数字，而不必生成完整可变长答案。
- 概率只定义在 1–5 条件上：运行时把 `lm_head.forward` 临时替换成只保留五个数字 token 权重的 `F.linear`，对五维 logits 做归一化，再从 prefill 尾部取该步概率。它不是原始全词表 softmax，也不是与 free 路径逐位相同的概率。
- 因此收益应看 token 数、同口径 job_s、可解析率和整数分一致性，不能把 MAE/QWK 的小数点变化解释成更准。

## Change

- `rewarder/batch_utils/terminal_reward_npu.py` 新增 `--format {free,score-prefix}`，**默认仍为 `free`**。`score-prefix` 做两件事：
  1. `prepare()` 在分词前把 `Score: ` 拼到 prompt 文本；20 集日志显示 prompt_tokens 每条增加 3。
  2. 只解码 `max_new_tokens=1` 的一个 token；在 `npu_engine.py` 中临时把 lm_head 收窄到五个数字 id，`_greedy_loop` 将五维索引映射回绝对 token id，并在 `finally` 恢复原层。
- 启用方式：`--format score-prefix`。产线 terminal 调用显式传入该参数；dense/rubric 不传，仍走各自格式。`guided_decoding` 标志保持 false，本方案不是通用 guided decoding。
- 记录的 `probabilities_source` 为 `prefill tail + narrowed lm_head`，输出记录带 `format` 字段，便于区分两种口径。
- 开关旁提醒：五个数字上的归一化概率**只适用于这个 terminal 评分口径**；下游若使用连续奖励，必须先做自己的回归。

## Verification

- **20 集同口径 A/B**：同一批 bf16、1 die、FLA、temperature 0 greedy；free 与 score-prefix 各 20 条。整数 score **20/20 一致**，输出文本 **20/20 一致**；每集 `job_s` 均值 **2.0540→1.5040 s（1.366×）**，`generate_s` 均值 **1.9915→1.4700 s**。整轮日志 elapsed 65→56 s 含加载，不能拿它代替 1.37×。
- 但连续量不是不变：20 集中 **6/20** 的 expected_score/probabilities 改变，最大 `|Δprob|=0.0280`、`|Δexpected|=0.0318`。
- **300 集 RoboRewardBench**（bf16、FLA、4 副本×1 die）：free 基线 n=300 → score-prefix n=300，均无缺失。MAE **0.43333→0.42333**，QWK **0.81777→0.82974**，exact 都 69.0%；整数分 **296/300 相同**，4 条变化全部是近平局（至少一侧 top-2 精确平局，另一侧 gap 约 0.038–0.062）。expected_score 有 **159/300** 不同、probabilities 有 **156/300** 不同，`|Δexpected|` 均值 0.004126、最大 0.0833，最大 `|Δprob|=0.0313`。
- score-prefix 输出 300/300 可解析为 `Score: [1-5]`。同一五 token 序列的探针只覆盖前 6 集（6/6），不是 300 集都做了 token 级检查。
- 证据为原始贡献者归档的 20 集同口径 A/B、300 集两次运行的输出/评测 JSON；无独立复跑，无 GPU 对照。

## Limits

- 只适用于 terminal 的 1–5 整数评分；不要外推到 dense、rubric、Captioner 或需要自由 rationale 的任务。
- 概率不是 full-vocab 概率，且 free 与 score-prefix 的 expected/probabilities 可不同；下游若依赖连续奖励，必须重新评估其校准与排序。
- MAE/QWK 的小幅变化来自近平局翻转，**不能写“更准”**；300 集是先后两次运行而非同进程交替 A/B。
- 未得到实测 `== wall:` 的 194→162 s 对照，故不报该墙钟倍数。性能主证据是 20 集同口径 `job_s`；只验证一个模型、硬件和 bf16 栈，版本升级后需重验。
