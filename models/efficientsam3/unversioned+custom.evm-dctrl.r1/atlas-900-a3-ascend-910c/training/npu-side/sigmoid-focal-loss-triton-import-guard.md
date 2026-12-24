---
type: Experience
kind: fix
id: efficientsam3/unversioned+custom.evm-dctrl.r1/atlas-900-a3-ascend-910c/training/npu-side/sigmoid-focal-loss-triton-import-guard
title: 无 Triton 环境导入 sigmoid focal loss 即崩，需导入守卫回退原生实现
summary: 上游损失实现在模块顶层导入 triton，无 Triton 的 NPU 训练环境导入即崩；加 ImportError 守卫并按可用性在 Triton kernel 与原生 PyTorch 实现间切换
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
- 前向按标志位分发：Triton 可用时走原 CUDA kernel 路径；不可用时走等价的原生 PyTorch 实现（同数学公式的 sigmoid focal loss），保持数值语义一致。
- 取舍：不为 NPU 编写新 Triton kernel，也不引入额外依赖；原生实现性能可接受且是本条的最小改动面。

## Verification

- 对照：守卫后同一环境重新启动训练，损失模块导入与前向计算正常，完成多 epoch 训练无再崩。
- 结果：训练链路打通；在种子对齐（见同目录 set-seeds-scales-with-max-epochs.md）修正后，最终精度偏差为 1e-3 量级，未见损失实现引入的额外偏差。
- 证据级别：原始贡献者实测（NPU 训练日志与启动记录）。

## Limits

- 原生 PyTorch 实现与 Triton kernel 存在浮点实现差异，聚合指标层面未观察到可见影响；对数值极端敏感的场景需逐算子另行对比。
- 其他模块若同样在顶层导入 CUDA 专有依赖（如部分自定义 CUDA 扩展），需要同样模式的守卫排查，本条只覆盖 focal loss 一处。
- 回滚：恢复原顶层导入即可，无状态残留；若环境后续安装 Triton，守卫自动走回 CUDA 路径。
