---
type: Experience
kind: fix
id: efficientsam3/unversioned+custom.evm-dctrl.r1/atlas-900-a3-ascend-910c/training/npu-side/sigmoid-focal-loss-triton-import-guard
title: 无 Triton 环境导入 sigmoid focal loss 即崩，需导入守卫回退原生实现
summary: 上游损失实现在模块顶层导入 triton，无 Triton 的 NPU 训练环境导入即崩；加 ImportError 守卫，导入失败时回退原生 PyTorch 实现，导入成功时走原 Triton 分支在 NPU 上未验证
model: efficientsam3
version: unversioned+custom.evm-dctrl.r1
target: atlas-900-a3-ascend-910c
stage: training
side: npu-side
category: operator
status: verified
tags: [training, operator, triton, focal-loss, import-guard]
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

- 场景：EfficientSAM3 定制变体训练迁移到 Atlas 900 A3 / Ascend 910C。torch_npu 训练环境未安装 Triton。
- 触发条件：训练启动在导入损失模块时崩溃，报 ModuleNotFoundError 指向 triton；可搜索关键字：ModuleNotFoundError triton、sigmoid_focal_loss、import triton、NPU 训练导入崩溃。
- 观察到的异常：崩溃点在损失实现文件的模块顶层 import，而非前向计算；与输入数据无关，导入即崩。

## Analysis

- 根因：上游 sigmoid focal loss 实现文件在模块顶层执行 import triton 与 triton.language as tl，CUDA 专用 Triton kernel 与模块导入耦合。NPU 训练环境没有该依赖，任何导入该模块的调用链都会失败。
- 影响：不是算子数值问题而是依赖可达性问题；不修复则训练流程无法启动。
- 已排除假设：torch 与 torch_npu 版本不兼容（其余模块导入正常）；损失实现逻辑错误（未执行到前向）；pip 安装遗漏（按交付决策不为 NPU 环境引入 Triton 依赖）。

## Change

- 在损失实现文件加 Triton 导入守卫：try/except ImportError 包裹顶层导入，失败置标志位为 False，不中断模块加载。
- 前向按导入标志位分发：导入失败时走按同一数学公式实现的原生 PyTorch sigmoid focal loss；导入成功时仍走原 Triton kernel 分支。当前分发条件只看 import 是否成功，不判断设备类型或 kernel 支持；该分支在 NPU 上的行为未验证。
- 取舍：不为 NPU 编写新 Triton kernel，也不引入额外依赖；原生 PyTorch 回退只确认功能可用，性能未测试，且是本条的最小改动面。

## Verification

- 对照：守卫后同一环境重新启动训练，损失模块导入与前向计算正常，完成多 epoch 训练无再崩。
- 结果：训练链路打通；在种子对齐（见 `../cpu-side/set-seeds-scales-with-max-epochs.md`）修正后，组合配置下最终评估 `top1-IoU` 偏差约 -0.0007（13 张验证集均值，最佳 ep15：GPU 0.9068 / NPU 0.9061）。该端到端结果只能说明组合配置完成训练且未再出现导入崩溃，不能单独证明损失回退实现未引入数值偏差；未做原生回退与 Triton kernel 的独立消融对照。
- 证据级别：原始贡献者实测（NPU 训练日志与启动记录）；原生回退只确认功能可用，性能未测，数值影响未单独隔离。

## Limits

- 原生 PyTorch 实现与 Triton kernel 可能存在浮点实现差异；当前只有组合配置的端到端训练记录，未对两种损失实现做独立数值或性能对照，不能量化其贡献。对数值极端敏感的场景需逐算子另行对比。
- 其他模块若同样在顶层导入 CUDA 专有依赖（如部分自定义 CUDA 扩展），需要同样模式的守卫排查，本条只覆盖 focal loss 一处。
- 回滚：恢复原顶层导入即可，无状态残留。若环境后续安装 Triton，守卫会因导入成功而进入原 Triton 分支；该分支在 NPU 上是否能编译/执行、是否有可用内核尚未验证，不能假设会自动走可用的 CUDA kernel；需按设备和内核支持补充分发条件并验证。
