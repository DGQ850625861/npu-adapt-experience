---
type: Experience
kind: fix
id: flashocc/flashoccv2+custom.fisheye.r1/atlas-900-a3-ascend-910c/training/npu-side/hccl-float64-allreduce
title: HCCL 不支持 float64：all_reduce 报 kDouble
summary: NumPy 默认 float64 经 torch.from_numpy 进入 HCCL all_reduce 会报 Unsupported data type at::kDouble；进入集合通信前显式转 float32。
model: flashocc
version: flashoccv2+custom.fisheye.r1
target: atlas-900-a3-ascend-910c
stage: training
side: npu-side
category: collective
status: verified
tags: [hccl, float64, all-reduce, dtype]
stack_npu: Ascend 910C (A3, 16 die)
stack_os: unknown
stack_python: unknown
stack_cann: 8.0.RC3
stack_driver: unknown
stack_torch: "2.1"
stack_torch_npu: "2.1"
stack_framework: unknown
updated: 2026-12-22
---

## Context

- 多 rank 训练或评估的指标聚合阶段出现：
  ```text
  RuntimeError: HCCL allreduce: Unsupported data type at::kDouble
  ```
- 常见触发：`metric = torch.from_numpy(np_counts).to(device); dist.all_reduce(metric)`，其中 NumPy 浮点计数/默认数组是 float64。
- 单卡或单进程不走多 rank all_reduce 时可能正常；训练 loss 里的具体触发案例见 `CE loss float64 类型提升`（`hccl-allreduce-kdouble-ce-loss-cast-float32.md`）。

## Analysis

- NumPy 默认浮点 dtype 常为 float64，`torch.from_numpy` 保留 dtype；归档验证栈上的 HCCL all_reduce 不接受 `at::kDouble`。
- 同类代码在支持 float64 的 GPU/NCCL 上可能正常，因此 GPU 能跑不能推出 NPU 多卡也能跑。
- 归档只公开了 `all_reduce` 的报错与验证，不能由此断言其他集合操作具有完全相同的版本行为。

## Change

- 在进入集合通信前显式转 float32：
  ```python
  metric = torch.from_numpy(np_counts).to(device).float()
  dist.all_reduce(metric)
  ```
- 若 float64 来自 class weights、`avg_factor`、除法类型提升或上游常量，同时处理源头；修复需落在你的仓库源码，不能只改容器 `site-packages`，否则重建容器会复发。
- 先确认输入 dtype 和最小多进程调用链，再决定 cast 位置；不要盲目把所有训练张量降为 float32。

## Verification

- 最小多进程脚本构造 `numpy float64 → torch tensor → all_reduce`：修复前复现 `kDouble` 报错，cast 后通过。
- 归档真实训练/评估中目标 `Unsupported data type` / `kDouble` 报错消失，修复前后指标值保持同一口径；归档记录 cast 后 mIoU 与训练锚点对齐。
- 证据级别：原始贡献者记录及最小复现；公开材料没有完整日志，也没有给出所有指标逐项数值。

## Limits

- 仅在 `stack` 所列版本验证；升级 CANN/torch_npu 后应在目标版本用最小复现重新确认 dtype 支持面。
- 把评估计数转 float32 在归档场景未改变 mIoU 结论；若指标依赖超大整数计数或超高精度，需单独评估数值误差。
- 单卡正常、多卡才崩溃时优先检查进入集合通信的 dtype；若 dtype 已是 float32 仍有同类报错，应检查其他通信参数或环境。
