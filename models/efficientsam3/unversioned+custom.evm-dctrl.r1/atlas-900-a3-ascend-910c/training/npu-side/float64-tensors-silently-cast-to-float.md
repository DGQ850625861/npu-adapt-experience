---
type: Experience
kind: fix
id: efficientsam3/unversioned+custom.evm-dctrl.r1/atlas-900-a3-ascend-910c/training/npu-side/float64-tensors-silently-cast-to-float
title: float64 张量在 NPU 静默降级 float32，匹配器数值路径需声明容差口径
summary: Hungarian 匹配代价链（torch.cdist 等）中的 float64 张量被 NPU 以 dtype cast replace with float 静默转 float32；收敛与对齐口径下无实质影响，严格逐数对齐场景需先排查 double/float64 用法
model: efficientsam3
version: unversioned+custom.evm-dctrl.r1
target: atlas-900-a3-ascend-910c
stage: training
side: npu-side
category: dtype
status: verified
tags: [training, dtype, float64, cdist, matcher, silent-degrade]
stack_npu: Atlas 900 A3 SuperPoD / Ascend 910C
stack_os: unknown
stack_python: unknown
stack_cann: 8.5.0
stack_driver: unknown
stack_torch: 2.7.1
stack_torch_npu: 2.7.1.post11
stack_framework: unknown
updated: 2026-12-29
---

## Context

- 场景：EfficientSAM3 定制变体训练（BinaryHungarianMatcherV2 代价计算链）与推理在 NPU 上运行；bf16 AMP 主干之外存在 float64 中间张量。
- 触发条件：profiler 采集运行时的日志出现 dtype 降级 WARNING；可搜索关键字：double dtype、dtype cast replace with float、cdist、float64、ToKernelNpu、silent cast。
- 观察到的异常：`Device do not support double dtype now, dtype cast replace with float`（ToKernelNpu.cpp:40）；同链路 `torch/functional.py` 报 Cannot create tensor with internal format（_VF.cdist 触发）。

## Analysis

- 根因：NPU 不支持 float64 计算，torch_npu 对 double 张量静默转 float 执行；本模型中来源是匹配器的代价矩阵计算链（cdist 与距离度量），上游以 float64 构造中间量。
- 影响定性：fp32 相对 fp64 的舍入差远小于匹配决策的翻转阈值；20 epoch 收敛（+1.1%，±5% 验收线内）与 S3 推理对齐（最大偏差 0.0001）在降级存在的前提下达标，实证无实质影响。
- 已排除假设：AMP 混淆（bf16 作用域不含该链路）；数据异常（两侧同数据同标签）。

## Change

- 处置为“识别 + 登记 + 容差口径声明”：不改上游 dtype 构造——改动收益低，且会破坏与 GPU 基线的逐数可比性。
- 通用动作：迁移 day-1 grep 训练/推理仓的 `double`/`float64`/`.double()` 用法并登记；凡命中且位于数值敏感路径（代价矩阵、统计聚合、坐标变换），在交付报告显式声明降级口径。
- 若后续出现匹配不稳定或指标抖动，优先排查该链路，可把代价矩阵显式转 float32 以消除隐式转换点。

## Verification

- WARNING 在 profiler 运行日志可复现；20 epoch 训练收敛与 S3 推理对齐（最大偏差 0.0001）在降级存在的前提下均达标。
- 证据级别：原始贡献者实测（运行日志级证据）。

## Limits

- 未逐算子量化 fp64 到 fp32 舍入差对匹配结果的边界情形；未验证 complex 等其他 dtype 在 NPU 的降级行为。
- 与 `sigmoid-focal-loss-triton-import-guard.md`（导入期守卫）、`roi-align-silent-cpu-fallback-in-mask-head.md`（运行期算子回退）同属静默降级家族，但机制不同：dtype 降级不改变执行设备，仅改数值位宽。
