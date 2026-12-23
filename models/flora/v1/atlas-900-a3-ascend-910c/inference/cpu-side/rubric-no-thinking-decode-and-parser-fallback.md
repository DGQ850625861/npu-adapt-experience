---
type: Experience
kind: optimization
id: flora/v1/atlas-900-a3-ascend-910c/inference/cpu-side/rubric-no-thinking-decode-and-parser-fallback
title: Rewarder rubric 的 --no-thinking opt-in：单集 job_s 401→6.2 s，10/10 可解析但仅 7/10 同分
summary: 在 rubric 用 chat template 关闭思考链并只在 no-thinking 模式整段回退解析，bf16/3072 同配置跨 run 的 10 集单集 job_s 均值 400.9→6.22 s、解析样本 20/30→30/30；7/10 同分、2 集由无效转有效、1 集变差且无 GT，不能叫更准。
model: flora
version: v1
target: atlas-900-a3-ascend-910c
stage: inference
side: cpu-side
category: performance
status: reproduced
tags: [rewarder, rubric, no-thinking, chat-template, output-parser, opt-in]
stack_npu: Ascend 910_9392 (A3 / 910C; 1 die per replica, 4 replicas for wall)
stack_os: Ubuntu 22.04 aarch64
stack_python: "3.11.14"
stack_cann: 8.5.0
stack_driver: 26.0.rc1
stack_torch: "2.11.0"
stack_torch_npu: "2.11.0"
stack_framework: Transformers 5.22.1
updated: 2026-12-22
---

## Context

- 场景：Flora Rewarder rubric 对视频片段给细粒度评分，模型默认生成较长的思考链再给答案。原 thinking 路径在 3072-token 预算下多条样本达到上限仍没有闭合的答案区，且解析失败被计为无效奖励。
- 目标：为 rubric 提供一个显式的低成本模式：关闭 chat template 的 thinking，直接输出短答案；同时保证解析器不会把没有思考结束标签的正常回答误判为空。
- 这是可选的提示模板/输出解析优化，不是解码 kernel、量化或模型权重变化。默认仍走 thinking。

## Analysis

- 原解析器 `core.split_thinking(gen)` 依赖思考结束标记；在 no-thinking 模板下模型不会再输出该标记，即使正文已经是答案 JSON，`answer` 仍为空，导致“模型答了但解析失败”。
- 所以必须同时做两件事：模板层设置 `enable_thinking=False`，让模型生成短直接答案；解析层只在 `--no-thinking` 时允许 `answer=gen` 的回退，thinking 模式不能把整段草稿（可能含数组）误当答案。
- 输出变短可大幅降低 decode 步数，但分数与答案语义会变：少了显式思考，行为不再与上游 thinking 路径一致。需要分别报告速度、可解析率和分数一致性，不能只看速度。

## Change

- `rewarder/batch_utils/rubric_reward_npu.py` 新增 `--no-thinking`（`dest=thinking, action=store_false`），默认 `thinking=True`；传给 `render(..., thinking=args.thinking)`，最终由 `apply_chat_template(enable_thinking=thinking)` 控制。
- 解析回退只在 `not args.thinking` 且 `answer` 为空时把整段 `gen` 当答案；thinking 模式保持原严格解析。记录 `thinking`、`quant`、`dtype`、`devices`、`sample.truncated`，截断定义为生成到 `max_new_tokens` 且最后一个 token 不是 EOS。
- 使用 `--no-thinking` 显式开启；生产脚本默认不传即保持 thinking。GPU 对拍或依赖原思考行为的场景不要启用。

## Verification

- 原始对照为同一 10 条 rubric episode、bf16、`max_new_tokens=3072`、temperature 1.0、n=3、单相机；基线归档是较早的 thinking 产物（文件缺 `thinking/quant/truncated` 字段，模式依据变更记录），no-thinking 新文件自证 `quant=none, thinking=False, dtype=bf16, devices=1`。
- **性能**：thinking 基线每集 `job_s` 均值 **400.9 s**（10 集总和 4009 s）→ 同预算、同精度、同 n=3 但跨 run 的 no-thinking **6.22 s**（总和 62.2 s），约 **64.5×**；后者 `nothink_ab_bf16.log` 4 副本×1 die 的 **`== wall: 61 s`**（含模型加载与合并，10/10、errors 0）。基线未保存同轮总 wall，故不报 27 min→58 s。
- **可解析性**：thinking 归档 30 个样本只解析 **20/30**，2 集 `scores=null`；no-thinking 归档 **30/30 解析、10/10 集有效**，全部 `truncated=False`，最大生成 64 token。没有回退逻辑时，no-thinking 模式会把已经给出的正常答案误判为空；回退修复了“有答案但被 `split_thinking` 清空”的问题。
- **分数变化（无 GT）**：7/10 集 `total` 完全相同；2 集从无效变为有效（约 0.999、1.000）；1 集从 **1.0 降到 0.25**。因此只能说更快、更常解析、多数同分，不能说“更准”或“所有分数不变”。
- no-thinking 的 total 均值 0.9246（10 集）；基线 0.9996 是仅 8 个有效集的均值，两者分母不同，不能并排当精度比较。
- 证据为原始贡献者的两份 10 集 JSONL 与 wall 日志；无独立复跑、无 GT、无 GPU 对照。

## Limits

- 只验证 10 条单相机 rubric、bf16/3072、n=3；4 相机长 prompt、其他 max token、dense/terminal 不适用。
- 无 GT，无法判定哪个分数更正确；有 1 集显著变差，所以不能把该开关当作精度保持的优化。RL 使用前必须做任务级奖励验证。
- no-thinking 是对上游 thinking 行为的显式改变，默认关；不要用于上游对拍。与 `--quant w8a8-mlp --max-new-tokens 256` 的旧混合运行（job_s 约 6.54 s）是不同配置，不引用其 62×。
- 基线文件缺完整模式/量化字段，虽有多数同分与 30/30 解析证据，仍只标 `reproduced`；需要独立同轮、含 GT 的 A/B 才能升格。
