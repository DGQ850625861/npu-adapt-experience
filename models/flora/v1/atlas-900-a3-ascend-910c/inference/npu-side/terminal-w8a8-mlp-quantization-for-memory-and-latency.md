---
type: Experience
kind: optimization
id: flora/v1/atlas-900-a3-ascend-910c/inference/npu-side/terminal-w8a8-mlp-quantization-for-memory-and-latency
title: Rewarder terminal 只量化 192 个 MLP Linear：HBM 51→35 GiB，单集 job_s 约降 7%
summary: terminal 是 prefill 主导负载，把 64 层 MLP 的 gate/up/down 共 192 个 Linear 转为 W8A8，显存 51.0→35.0 GiB、300 集 job_s 均值约降 7.1%；整数分 293/300 相同但概率/连续奖励大量变化，不是精度提升或输出等价。
model: flora
version: v1
target: atlas-900-a3-ascend-910c
stage: inference
side: npu-side
category: dtype
status: verified
tags: [rewarder, terminal, quantization, w8a8, int8, hbm, mlp]
stack_npu: Ascend 910_9392 (A3 / 910C; 4 replicas x 1 die)
stack_os: Ubuntu 22.04 aarch64
stack_python: "3.11.14"
stack_cann: 8.5.0
stack_driver: 26.0.rc1
stack_torch: "2.11.0"
stack_torch_npu: "2.11.0"
stack_framework: Transformers 5.22.1; custom npu_quant
updated: 2026-12-23
---

## Context

- 场景：Flora Rewarder terminal 的终局评分。score-prefix 后每条只解一个数字 token，负载由 prefill 主导；bf16 权重约 51.0 GiB/die，希望同时降低常驻显存与部分时延。
- 目标不是追求更高精度分，而是在已能运行的 terminal 上量化部分线性层；必须单独检查显存、时延、整数分、连续奖励与概率的变化。

## Analysis

- 原始 int8 微基准表明收益强烈依赖 M：decode M=1 的 MLP gate/up 为 bf16 63.9 µs → int8 75.8 µs（0.84×），down 为 74.7→97.5 µs（0.77×），**decode 反而更慢**；prefill M=4096 的 gate/up 2.5→1.5 ms（1.68×）、down 2.4→1.4 ms（1.64×）。
- 因此只考虑 prefill 占比高的 terminal，并只量化 MLP 的 gate/up/down；不量化 GDN delta rule、attention q/k/v/o 或 lm_head。`in_proj_qkv` 的 int8 微基准虽快 1.46×，但不在实际量化范围内。
- int8 的数值误差约 1.3e-2（MLP 微基准），必然改变连续 logits；所以“整数分多数一致”与“概率不变”不能混为一谈。

## Change

- `rewarder/batch_utils/npu_quant.py` 把 `language_model` 每层的 `mlp.gate_proj`、`mlp.up_proj`、`mlp.down_proj` 共 **64×3=192 个 Linear** 替换为 W8A8Linear：
  - 权重 per-output-channel 对称 int8 量化，保留 float32 scale；
  - 激活用 `npu_dynamic_quant` 做 per-token 动态量化，再走 `npu_quant_matmul`，bias 仍按原语义加回；
  - 两阶段事务化：先在 CPU 预算全部 `(wq, scale)`，再替换模块并释放原 bf16 权重，避免半量化状态。
- 开关为 `--quant {none,w8a8-mlp}`，**默认 `none`**；当前 terminal 驱动示例未默认传 `--quant`，需显式开启。权重文件不改，关闭后重新加载即可回退；转换后同进程不能热切回 bf16。
- 开关旁提醒：保持**默认关闭**；单 token 解码的 int8 可能比 bf16 慢（0.73–0.84×），不要直接把这套只量化 MLP 的配置搬到长文本生成或 decode 主导负载。

## Verification

- 300 集同数据同 4 个 shard、4 副本×1 die、同为 score-prefix：bf16 组日志 HBM **51.0 GiB**；量化组明确打印 `W8A8 MLP: 192 linears converted`，HBM **35.0 GiB**（约省 16 GiB）。
- 同一 300 集，每集 `job_s` 均值 **1.5993→1.4862 s**（约 −7.1%）；四个副本的 elapsed 最大值 **150→141 s**（约 −6.0%，含加载，不是总墙钟）。报告中的 162→153 s 是推算值，未作为本条实测证据。
- 质量/输出：bf16 → W8A8 的 MAE **0.42333→0.41000**、QWK **0.82974→0.83455**、exact **69.0%→70.0%**；整数 score **293/300 相同**，7 条变化都是近平局（两侧 top-2 最大 gap 0.1836）。但 expected_score 有 **267/300** 不同、probabilities 有 **268/300** 不同，`|Δexpected|` 均值 0.02420、最大 0.1927，最大 `|Δprob|` 0.1444。
- 当前两阶段实现重跑 300 集得到 `terminal300_wall_out.jsonl`，与较早 `quant300_out.jsonl` 的 score/expected/probabilities **300/300 相同**，支持转换实现的确定性复现；这仍不是与 bf16 输出等价。
- 证据为原始贡献者归档的微基准、日志、300 集输出与评测 JSON；无独立复跑，无 GPU 对照。

## Limits

- 只验证 Rewarder terminal、score-prefix 的已测 300 集与 bf16 基座；**不能外推到 dense、rubric、Captioner**；dense 已观察到跨精度输出漂移，不应沿用 terminal 量化。
- 不能宣称全面提速：M=1 decode 的 int8 比 bf16 慢 0.73–0.84×；本收益来自 prefill 主导且仅量化 MLP。更小的 prefill 或 decode 主导负载可能无收益。
- 不能宣称更准或输出不变：7 个整数分翻转与大面积连续概率漂移必须随部署决策一起评估。RL 若使用 expected_score，应重新测奖励稳定性。
- 默认 none、磁盘权重不变；量化后释放 bf16 权重，回退需重启重载。无多随机种子重复或独立复跑。
