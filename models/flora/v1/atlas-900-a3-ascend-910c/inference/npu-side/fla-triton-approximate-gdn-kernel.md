---
type: Experience
kind: optimization
id: flora/v1/atlas-900-a3-ascend-910c/inference/npu-side/fla-triton-approximate-gdn-kernel
title: 显式前代后改用 FLA/Triton 近似 GDN，Rewarder prefill 单算子再快 1.41–1.81×
summary: 在已能运行的 Rewarder 纯 PyTorch GDN 路径上启用 FLA/Triton 内核，T=2822/3995 的 GDN 调用由显式前代 21.9/28.7 ms 降到 12.1/20.3 ms，但输出是近似的；300 集分数 298/300 相同，不能当作无损替换。
model: flora
version: v1
target: atlas-900-a3-ascend-910c
stage: inference
side: npu-side
category: operator
status: verified
tags: [gdn, fla, triton, approximate-kernel, prefill, rewarder]
stack_npu: Ascend 910_9392 (A3 / 910C; microbenchmark 1 die, Rewarder regression 4 die pipeline)
stack_os: Ubuntu 22.04 aarch64
stack_python: "3.11.14"
stack_cann: 8.5.0
stack_driver: 26.0.rc1
stack_torch: "2.11.0"
stack_torch_npu: "2.11.0"
stack_framework: Transformers 5.22.1; FLA/triton-ascend with triton 3.6.0
updated: 2026-12-22
---

## Context

- 场景：Flora Rewarder 终局奖励的 Qwen3.5 GDN prefill。先采用纯 PyTorch 显式前代后，T=3995 一次 GDN 仍需约 28.7 ms；目标是在已能运行的路径上继续缩短 prefill。
- 适配运行时已经把一套托管的 FLA/triton-ascend 放在 `FLORA_FLA_LIB`，Transformers 导入时会探测并绑定到 FLA 的 `chunk_gated_delta_rule`。
- 候选不是新写算子，而是让 FLA 的 Triton 近似内核接管 GDN，比较其单算子收益、数值误差和 Rewarder 业务回归。

## Analysis

- 同一进程取原始纯 PyTorch 函数，保留其显式前代分支作为基线，再调用 FLA 的 GDN；输入、随机种子、warmup 和计时循环相同，只有后端实现变化。
- FLA 在 T=3995 的原始日志仍报告 64 KiB UB fallback；本条的 FLA 20.3 ms 是回退状态下的数据，不能再与 UB 覆盖后的 12.2 ms 混写。UB 容量调整是独立决策。
- FLA 对参考 `solve_triangular` 的相对误差为 0.00704/0.00735、`cos_min` 为 0.99670/0.99342（T=2822/3995），明确是数值近似，不是数学等价或逐位一致。

## Change

- 在导入 `transformers` 前把托管的 FLA/triton-ascend 目录加入 `sys.path`，并设置持久化 Triton 缓存；运行时 `npu_runtime.activate()` 负责这件事。只有库目录存在且未设 `FLORA_NO_FLA=1` 时才启用。

```bash
# 路径用占位符，指向实际部署的托管目录
export FLORA_FLA_LIB=<managed-fla-triton-dir>
export TRITON_CACHE_DIR=<persistent-triton-cache-dir>
unset FLORA_NO_FLA
```

- 做纯 PyTorch A/B 时设 `FLORA_NO_FLA=1`，否则 Transformers 会绑定 FLA，参考分支不会运行。
- 不需要改 GDN 数学公式或模型权重。若数值或下游行为不可接受，设 `FLORA_NO_FLA=1` 回退纯 PyTorch 路径。

## Verification

- 原始同进程、同输入微基准（B=1、H=48、K=V=128、BF16 q/k/v、seed 0，warmup 后同步 5 次均值）：

| T | 显式前代（纯 PyTorch） | FLA/Triton | 派生加速比 | FLA vs solve 相对误差 / cos_min |
|---:|---:|---:|---:|---:|
| 2822 | 21.9 ms | 12.1 ms | 1.81× | 0.00704 / 0.99670 |
| 3995 | 28.7 ms | 20.3 ms | 1.41× | 0.00735 / 0.99342 |

- Rewarder terminal 300 集，两条路径都为 4 die 连续层块流水线：显式前代 vs FLA 的整数 score **298/300 相同**；2 条变化均从 2 到 3，处在 2.5 评分边界。两者相对 GT 的 MAE 都为 **0.4333**，没有显示总体质量下降，但不是输出等价证明。
- FLA 输出与纯 PyTorch 的逐条概率/连续分可能不同；上表误差说明必须按“近似内核 + 业务回归”使用。
- 证据为原始贡献者归档的微基准和 300 集集成回归，不是本仓库独立复跑；无 GPU 侧对照。

## Limits

- 只对 Flora Rewarder terminal 的已测长度和 4 die 流水线给出验证；不能外推到 Captioner、annotation、dense 或 rubric。
- 不是无损替换：不保证 `cos_min=1`、逐位相等或对所有评分边界保持整数分。若下游使用连续概率，必须重新验证。
- FLA 只在回退 UB 的状态下测了本条的 1.41–1.81×；另行设置 192 KiB UB 容量覆盖是另一项改动，不能把两个倍率相乘冒充同口径结果。
- 托管 FLA/triton-ascend 版本、CANN/驱动升级或不同硬件可能需要重验；原始 300 集三路的 `'!!!!'` 重试错误数为 0/9/8（原路径/显式前代/FLA），B 与 C 都有且原因未定，不能写成与 FLA 无关或归因于 FLA 内核。
