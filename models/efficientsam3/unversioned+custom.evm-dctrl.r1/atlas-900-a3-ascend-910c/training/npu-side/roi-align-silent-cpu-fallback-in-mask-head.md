---
type: Experience
kind: fix
id: efficientsam3/unversioned+custom.evm-dctrl.r1/atlas-900-a3-ascend-910c/training/npu-side/roi-align-silent-cpu-fallback-in-mask-head
title: torchvision roi_align 在 NPU 无算子实现，运行期静默回退 CPU
summary: EV-M mask 头调用的 torchvision::roi_align 与反向算子在 NPU 后端无实现，运行期静默回退 CPU 并打 WARNING；建模期设备落位断言对此无感，需运行日志 grep 与 profiler AI_CPU 占比定位
model: efficientsam3
version: unversioned+custom.evm-dctrl.r1
target: atlas-900-a3-ascend-910c
stage: training
side: npu-side
category: operator
status: verified
tags: [training, operator, cpu-fallback, torchvision, roi-align, profiling]
stack_npu: Atlas 900 A3 SuperPoD / Ascend 910C
stack_os: unknown
stack_python: unknown
stack_cann: 8.5.0
stack_driver: unknown
stack_torch: 2.7.1
stack_torch_npu: 2.7.1.post11
stack_framework: torchvision（torch 2.7.1 配套版本）
updated: 2026-12-29
---

## Context

- 场景：EfficientSAM3 定制变体（EV-M-B1）训练迁移完成后做性能画像。模型整体构建在 NPU 上，建模期设备落位断言（device/参数量/权重覆盖三件套）通过。
- 触发条件：torch_npu.profiler 采集训练 3 个稳定 step 时，运行日志出现算子回退 WARNING；可搜索关键字：roi_align、npu_cpu_fallback、VariableFallbackKernel、torchvision NPU、CPU fallback、operator fallback。
- 观察到的异常：`torchvision::roi_align` 与 `torchvision::_roi_align_backward` 每步各触发一次 CPU 回退 WARNING（正反向各一次），另有 `aten::_assert_async` 同类回退；训练精度与收敛不受影响。

## Analysis

- 根因：EV-M 的 mask 分支特征对齐依赖 torchvision 的 roi_align，torchvision 的 NPU 后端未注册该算子，torch_npu 自动回退机制将其落到 CPU 执行并打 WARNING。
- 关键机制：静默回退发生在运行期而非建模期——权重与参数都在 NPU 上，落位断言全绿；只有执行到该算子才触发。`../../../../unversioned+custom.cleanretrain.r1/atlas-900-a3-ascend-910c/training/cpu-side/sanity-check-device-landing.md` 建立的建模期断言对这类回退天然无感，两层检查互补。
- 证据：profiler 采集运行日志的 WARNING 原文（VariableFallbackKernel.cpp:257，npu_cpu_fallback）；op_statistic.csv 中 AI_CPU 类型算子合计占比 0.96%，roi_align 不在前列，说明单步耗时影响低于该统计分辨率（约 4ms）。
- 已排除假设：训练数值错误（20 epoch 收敛偏差 +1.1% 在 ±5% 验收线内）；显存异常（峰值 5.00GB/11GB）。

## Change

- 处置为“识别 + 登记 + 量级评估后暂保留回退”：当前单步开销在噪声量级，替换实现的收益不足以抵消引入数值回归的风险。
- 长期方向（未实施）：以 torch_npu 支持的等价实现替换（如基于 grid_sample 的 RoIAlign 重写，或待 torchvision 提供 NPU 算子），替换后必须按交付评估口径重跑精度回归。
- 通用动作：性能画像前先 grep 运行日志中 "fallback"/"not currently supported" WARNING 清单，把回退算子登记为已知项，避免把 CPU 往返耗时误归因为 NPU 算子慢。

## Verification

- 对照：profiler 采集 181 步中 3 个稳定 step 的运行日志与 op_statistic.csv，WARNING 与 AI_CPU 占比可复现；正式 20 epoch 训练一次通过（train_all_loss +1.1% 在 ±5% 验收线内）。
- 结果：回退算子清单完整登记（roi_align 正反向、_assert_async），量级评估完成，不阻塞交付。
- 证据级别：原始贡献者实测（运行日志与 profiler 产物级证据）。

## Limits

- 量级结论（单次低于 4ms）来自 AI_CPU 统计分辨率的推断，非逐算子精确计时；若 mask 头调用频次增大（多目标、多次 RoI），回退耗时占比会上升，需要重估。
- 未验证 torchvision 其他算子在 NPU 的回退情况；未验证等价实现替换后的精度与性能。
- 关联经验：`../../../../unversioned+custom.cleanretrain.r1/atlas-900-a3-ascend-910c/training/cpu-side/sanity-check-device-landing.md`（建模期断言层）、`sigmoid-focal-loss-triton-import-guard.md`（导入期守卫层）——三层分别覆盖建模期、导入期、运行期的静默降级。
