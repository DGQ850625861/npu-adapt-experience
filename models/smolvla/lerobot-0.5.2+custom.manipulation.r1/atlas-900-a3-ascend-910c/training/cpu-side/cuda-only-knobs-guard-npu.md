---
type: Experience
kind: fix
id: smolvla/lerobot-0.5.2+custom.manipulation.r1/atlas-900-a3-ascend-910c/training/cpu-side/cuda-only-knobs-guard-npu
title: CUDA 专属旋钮需加可用性护栏，设备选择需补 npu 分支
summary: lerobot 训练/评估入口的 cudnn benchmark、TF32 等设置按 torch.cuda.is_available() 加护栏，auto_select/is_available 类工具补 npu 分支，避免 NPU 环境误配或直接报错。
model: smolvla
version: lerobot-0.5.2+custom.manipulation.r1
target: atlas-900-a3-ascend-910c
stage: training
side: cpu-side
category: launcher
status: reproduced
tags: [device-selection, cudnn, tf32, launcher-guard]
stack_npu: Atlas 900 A3 / Ascend 910C（单 die 评测，4 die 训练）
stack_os: Ubuntu 22.04 aarch64
stack_python: "3.12"
stack_cann: "9.0.0"
stack_driver: unknown
stack_torch: "2.8.0"
stack_torch_npu: 2.8.0.post5
stack_framework: lerobot 0.5.2
updated: 2026-12-23
---

## Context

- SmolVLA（LeRobot 0.5.2 实现）微调迁移到 Ascend 910C；框架入口处存在多处 CUDA 假设。
- 训练日志佐证框架兜底：`WARNING lerobot.configs.policies: Device 'cuda' is not available. Switching to 'npu'.`

## Analysis

- `torch.backends.cudnn.benchmark`、TF32 等 CUDA 专属旋钮在无 CUDA 环境设置可能产生误导，部分路径会直接报错。
- `auto_select_torch_device` / `is_torch_device_available` 没有 npu 分支时会选错或拒选设备；AMP 可用性判断只认 cuda。

## Change

- lerobot_train.py / lerobot_eval.py：CUDA 专属设置包进 `if torch.cuda.is_available():`。
- `is_amp_available()` 对 npu 返回 True；`auto_select_torch_device` / `is_torch_device_available` 增加 npu 分支。

## Verification

- NPU 环境训练/评估能选到 npu 设备并进入 AMP 路径；CUDA 旋钮不再被设置。
- 归档未提供修前/修后的完整命令、日志或受影响入口清单，因此保持 `reproduced`。

## Limits

- 护栏只覆盖入口层；框架更深层的 CUDA 假设靠 `../npu-side/searchsorted-bucketize-bf16-unsupported.md` 等算子补丁条目逐个处理。
- 验证限于所列软件栈的入口选择与 AMP 路径；升级 lerobot、torch 或 torch_npu 后需重新确认设备选择逻辑。
