---
type: Experience
kind: fix
id: smolvla/lerobot-0.5.2+custom.manipulation.r1/atlas-900-a3-ascend-910c/training/cpu-side/torchcodec-fallback-pyav
title: aarch64 不装 torchcodec，视频解码回退 pyav
summary: aarch64 的 torchcodec wheel 要求 torch>=2.11，与 torch 2.8.0 + torch_npu 2.8.0.post5 栈冲突；不装 torchcodec 让 lerobot 回退 pyav，训练日志确认视频加载正常并完成 250k 步训练，但解码路径与 GPU 侧不同。
model: smolvla
version: lerobot-0.5.2+custom.manipulation.r1
target: atlas-900-a3-ascend-910c
stage: training
side: cpu-side
category: environment
status: verified
tags: [torchcodec, pyav, video-decode, aarch64]
stack_npu: Atlas 900 A3 / Ascend 910C（4 die 训练）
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

- SmolVLA 训练需要视频输入解码；lerobot 优先使用 torchcodec。
- 构建文件注释记录约束：aarch64 的 torchcodec wheel 需要 torch>=2.11，与 torch 2.8.0 + torch_npu 2.8.0.post5 栈冲突。

## Analysis

- 不装 torchcodec 时 lerobot 明确回退：`WARNING:'torchcodec' is not available in your platform, falling back to 'pyav'`。
- 训练流程可以正常使用 pyav 解码；但这只证明替代路径可用，不代表与 torchcodec 逐帧一致，跨平台逐帧对齐实验需注意解码差异。

## Change

- 镜像构建不安装 torchcodec，接受 pyav 回退；解码相关依赖（av）按项目依赖清单固定版本。

## Verification

- 训练日志确认出现 pyav 回退提示，视频数据加载正常，并完成 250k 步训练。
- 证据为原始贡献者的训练归档；未测逐帧解码一致性、吞吐或内存差异。

## Limits

- 不能把回退写成“解码功能无损”：pyav 与 torchcodec 的解码细节（色彩空间、帧对齐）可能有差异；跨平台逐帧比对实验需统一解码路径。
- 仅验证所列 aarch64、torch/torch_npu 与 lerobot 版本组合；其他 Python、torch 或硬件环境是否同样受 wheel 约束需重查。
