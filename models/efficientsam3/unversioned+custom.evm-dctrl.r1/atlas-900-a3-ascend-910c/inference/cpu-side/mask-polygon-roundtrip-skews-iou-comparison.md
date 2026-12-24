---
type: Experience
kind: fix
id: efficientsam3/unversioned+custom.evm-dctrl.r1/atlas-900-a3-ascend-910c/inference/cpu-side/mask-polygon-roundtrip-skews-iou-comparison
title: bool mask 经 COCO polygon 往返重算后 top1-IoU 偏低，混用口径产生假象偏差
summary: 官方评测以 bool mask 直算 top1-IoU，GPU 0.9068 / NPU 0.9061（13 图 ep15 均值，差 -0.0007）；GPU 可视化副本把导出的 COCO polygon 再栅格化回 mask 重算后降至 0.9031（-0.0037），与 NPU 直算值混减得到 +0.0030 的假象偏差
model: efficientsam3
version: unversioned+custom.evm-dctrl.r1
target: atlas-900-a3-ascend-910c
stage: inference
side: cpu-side
category: evaluation
status: verified
tags: [inference, evaluation, top1-iou, polygon, mask-roundtrip]
stack_npu: Atlas 900 A3 SuperPoD / Ascend 910C
stack_os: unknown
stack_python: unknown
stack_cann: 8.5.0
stack_driver: unknown
stack_torch: 2.7.1
stack_torch_npu: 2.7.1.post11
stack_framework: unknown
updated: 2026-12-24
---

## Context

- 场景：EfficientSAM3 定制变体交付评测。评估口径为 13 张验证集图像、ep15 权重、逐图 `top1-IoU` 后求均值（0–1，越高越好）。官方指标对 GPU/NPU 都用 bool mask 直算；官方导出的副本另把 mask 序列化为 COCO polygon，可视化/报告链路会把该 polygon 再栅格化回 mask 重算 IoU。
- 触发条件：报告中出现两个方向相反的偏差值（约 -0.0007 与约 +0.0030）；可搜索关键字：COCO polygon、rasterize、mask to polygon、IoU 偏低、top1-IoU 口径、mask 往返。
- 观察到的异常：GPU 官方 bool mask 直算均值为 0.9068；GPU 可视化副本做 polygon 往返后的重算均值为 0.9031（13 图中 12 图偏低，均值差 -0.0037）。NPU 官方直算均值为 0.9061；NPU 的 polygon 往返值未测。

## Analysis

- 官方口径与导出副本是两件事：官方评测指标本身用 bool mask 直接计算，GPU 0.9068 / NPU 0.9061 就是该口径，GPU 与 NPU 使用同一评测器和同一处理链路。官方评测另外导出的副本把 mask 存成 COCO polygon（近似化存储）；这不改变官方直算指标。
- 二次重算损耗：可视化/报告链路把导出的 polygon 栅格化回 mask 再重算一遍 IoU，构成 polygon 往返的二次口径。栅格化边界取舍使 GPU 侧从直算均值 0.9068 降到往返均值 0.9031（差 -0.0037，13 图 12 图为负）；单图最大差约 -0.0097（0.7741 降至 0.7644）。该损耗只在可视化副本的重算口径里，不是官方指标，也不是设备执行差异。
- 假象来源：取数时混了链路——GPU 一侧取了可视化 polygon 往返后的 0.9031，NPU 一侧取了官方直算的 0.9061，于是得到 `+0.0030 = 0.9061 - 0.9031`。这不是同口径的跨设备差，不能据此说 NPU 更优或更差。
- 正确的同口径比较只使用官方 bool mask 直算值：`-0.0007 = 0.9061 - 0.9068`（NPU − GPU）。这是本条数据支持的官方口径跨设备差；与上面的 +0.0030 不是同一指标含义，不能混写。

## Change

- 口径收敛：跨设备精度对比一律使用官方评测的 bool mask 直算 `top1-IoU` 均值；不用 GPU 的 polygon 往返重算值 0.9031 与 NPU 的直算值 0.9061 相减。
- 可视化/报告中对 polygon 往返重算值标注“可视化副本、非官方指标”（例如 GPU 的 0.9031 与直算 0.9068 的差值为 -0.0037）；把混用两口径的对比处改回官方直算值，并以 -0.0007 作为正式的跨设备偏差。
- 取舍：不修改官方评测器或已导出的 polygon 副本格式；polygon 副本仍可用于可视化展示，只约束取数口径与标注，避免把二次重算损耗误读为设备差异。

## Verification

- 统一口径：同一批 13 张验证集图像、ep15 权重、同 GT，逐图 `top1-IoU` 后求均值。

| 设备 | 官方指标：bool mask 直算 | 可视化/报告副本：polygon 往返后重算 | 差值（往返 − 直算） |
|---|---:|---:|---:|
| GPU | 0.9068 | 0.9031（实测） | -0.0037（13 图中 12 图为负） |
| NPU | 0.9061 | 未测 | 不适用 |

- 官方同口径跨设备差：`-0.0007 = NPU 直算 0.9061 - GPU 直算 0.9068`。
- 混用口径的假象：`+0.0030 = NPU 直算 0.9061 - GPU polygon 往返 0.9031`；两项来自不同口径，不能作为设备执行或算子精度的证据。
- GPU 往返损耗明细（仅可视化副本实测）：13 图均值 0.9068 → 0.9031（差 -0.0037，12/13 为负）；单图最大损耗约 -0.0097（0.7741 → 0.7644）。NPU 的 polygon 往返值未测，不能假定其损耗与 GPU 相同。
- 证据级别：原始贡献者实测（同一评估记录与 GPU 逐图两口径差值核对）；未独立复跑，样本仅 13 张验证集图像的一个 ep15 权重。

## Limits

- 结论仅适用于本次 13 张验证集图像、ep15 权重、该评测器和该 polygon 栅格化实现；样本很小，不能外推到全量验证集、其他权重或其他实现。
- polygon 栅格化参数（抗锯齿、连通性等）不同会改变损耗幅度；本条数值只代表本次实现。单图最大损耗 -0.0097 与大目标/小目标的边界像素占比有关，是本次观测，不是普遍常数。
- NPU 的 polygon 往返值未测；本条只量化 GPU 可视化副本的往返损耗并解释混口径假象，不做 GPU/NPU 的 polygon 损耗对比，也不能替代官方直算口径的设备对比。
- 适用于“官方直算指标 + 导出 polygon 副本再栅格化重算”的二次口径；若评测直接输出 bool mask 则没有该往返损耗。
- 回滚：取数口径规则与可视化注记可独立撤销；未修改官方评测实现。
