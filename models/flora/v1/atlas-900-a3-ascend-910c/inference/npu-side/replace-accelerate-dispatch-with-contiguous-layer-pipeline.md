---
type: Experience
kind: fix
id: flora/v1/atlas-900-a3-ascend-910c/inference/npu-side/replace-accelerate-dispatch-with-contiguous-layer-pipeline
title: accelerate.dispatch_model 多 die 前向出现层 16 指数放大与 NaN，改用手写连续层块流水线
summary: Rewarder 在 4 die 上使用 accelerate.dispatch_model 时 BF16 从层 16 起数值逐层放大并出现 NaN；改用手写连续层块 PP、只跨卡搬前向输入后恢复有效输出，300 集 score 与 4 副本 300/300 相同。
model: flora
version: v1
target: atlas-900-a3-ascend-910c
stage: inference
side: npu-side
category: numerics
status: verified
tags: [rewarder, multi-die, pipeline-parallel, accelerate, nan, numerics]
stack_npu: Ascend 910_9392 (A3 / 910C; 4 die pipeline)
stack_os: Ubuntu 22.04 aarch64
stack_python: "3.11.14"
stack_cann: 8.5.0
stack_driver: 26.0.rc1
stack_torch: "2.11.0"
stack_torch_npu: "2.11.0"
stack_framework: Transformers 5.22.1; accelerate dispatch_model
updated: 2026-12-22
---

## Context

- 场景：Flora Rewarder（Qwen3.5，64 层）单 die 约 51 GiB 权重，希望把一份模型按层放到 4 个逻辑 die 上做推理。
- 最初走 `accelerate.dispatch_model(model, device_map)` 的自动分片/钩子路径。4 die、BF16 前向出现确定性异常：层 16 的 `absmax` 从上一层约 123 跳到约 239，之后逐层增大；层 24 出现 `inf`，层 25 起出现 `NaN`，最终 logits 为 NaN。
- 同一时期 BF16 多 die 文本探针还输出乱码或只有感叹号，终端答案解析抛 `ValueError: unexpected terminal answer`；FP32 没有立刻 NaN，但数值同样失控。

## Analysis

- 原始层轨迹：4 die BF16 的 L16 `absmax≈239`（L15 约 123），随后逐层指数增长，L24 `inf`，L25 起 NaN。4 die FP32 的 L16 ratio 为 2.000，最终 L63 约 3.48e16，logits top-5 仍是异常标点。
- 三次 4 die FP32 重复都在 L16 附近开始偏离，但后段放大轨迹不一致（L63 约 3.48e16、1.87e36、3.48e16），符合数值放大后进入混沌，而不是可稳定逐位复现的单个常量错误。
- 对照排除了被测的简化跨 die 搬运与算子：BF16/FP32 `.to()` 跨 die 的 `equal=True`、`maxdiff=0`，简化 matmul、RMSNorm 和 64 次 ping-pong 也一致。**没有直接插桩 accelerate 的具体 hook**，所以只能说异常集中在 dispatch 自动分片路径，不能声称已定位到某个 hook 或算子缺陷。
- 手写连续层块流水线避开自动 dispatch 后不再出现上述 NaN；这是已测规避方案，不等于修好了 accelerate 上游。

## Change

- 用 `rewarder/batch_utils/pp_npu.py` 的连续层块 PP 替代 `dispatch_model`。按参数字节数把 64 层切成 4 个连续块，原始日志中的切分为 **13 / 17 / 17 / 17** 层；embedding 与 vision 在 die 0，final norm 与 `lm_head` 在末 die。
- 用 pre-hook 把前向需要的 `hidden_states`、`position_embeddings`、`attention_mask`、`position_ids` 搬到下一 die；**不搬 `past_key_values`**。原始 4 die HBM 记录为每卡约 14.54 / 14.13 / 14.13 / 16.44 GiB，设备总容量 61.27 GiB。
- 单 die 原路径保留作正确性参考；多 die 不再用自动 dispatch 钩子。该方案以显存换层间搬运，目标是把模型放进 4 die，不承诺单请求加速。

## Verification

- 异常原始证据：`diag_gdn_ops_bf16.log` 的 4 die dispatch 层 15→16 跳变与 L24 inf、L25 NaN；`diag_residual_fp32.log` 与 `rep_A/B/C.log` 的 FP32 放大；`hf8f_c.log`、`probe_lm2.log` 的乱码/NaN logits。
- 修复后 4 die 手写 PP 的 20 集输出与单 die 原路径 `rewarder_terminal_300.jsonl` 前 20 集对比：score、expected_score、probabilities **20/20 相同**。注意原始比较的是 JSON 已四舍五入的业务字段，未归档原始 logits 张量等价或哈希。
- 300 集 terminal：4 die 流水线 `rewarder_eval_repo.json` 与 4 副本数据并行 `rewarder_eval_par4.json` 都 n=300、无缺失，MAE **0.433333**、QWK **0.817769**、exact **0.69**。逐条重算整数 score **300/300** 相同；但 expected_score 298/300、probabilities 296/300 相同，`max|Δexpected|=0.0725`，不能扩写为所有数值逐位一致。
- 证据为原始贡献者的层探针、修复后 20 集业务回归与 300 集集成结果；无独立复跑。

## Limits

- 只证明 4 die 连续层块 PP 绕开了该自动 dispatch 的数值异常；没有证明 accelerate 内部具体根因，也不保证其他层切分、其他模型或框架版本。
- 只验证到业务字段记录精度（4 位小数）；未证明 logits/张量逐位一致，不保证 expected_score 与 probabilities 完全不变。
- 修复后的 300 集归档有 300 个唯一 id 但含 5 行错误后经重试补齐；其他运行还有偶发重试，不能宣称“多 die 再无 NaN/零错误”。这些残余也未归因到本条。
- 流水线用于容量扩展，不应当作单请求加速证据；单 die 能装下的 terminal/dense 吞吐方案属于另一条并行策略经验。
