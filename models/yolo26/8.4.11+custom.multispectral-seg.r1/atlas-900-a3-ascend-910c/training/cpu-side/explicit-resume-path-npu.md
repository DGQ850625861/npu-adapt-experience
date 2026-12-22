---
type: Experience
kind: fix
id: yolo26/8.4.11+custom.multispectral-seg.r1/atlas-900-a3-ascend-910c/training/cpu-side/explicit-resume-path-npu
title: 断点续训显式传 last.pt 绝对路径，避免隐式 resume 找错设备
summary: NPU 多卡断点续训不稳定时，用环境变量显式传入 last.pt 的绝对路径构造 YOLO 模型，避免 ultralytics 默认 resume 依赖隐式目录与设备信息解析。
model: yolo26
version: 8.4.11+custom.multispectral-seg.r1
target: atlas-900-a3-ascend-910c
stage: training
side: cpu-side
category: launcher
status: verified
tags: [resume, checkpoint, yolo26, launcher]
stack_npu: Ascend 910C（8 卡 16 die，训练使用 14 die）
stack_os: unknown
stack_python: "3.10.17"
stack_cann: unknown
stack_driver: unknown
stack_torch: "2.4.0"
stack_torch_npu: 2.4.0.post4
stack_framework: ultralytics 8.4.11
updated: 2026-12-22
---

## Context

- YOLO26x-seg 多光谱分割模型需要长训练和断点续训。
- 归档入口通过环境变量 `NPU_RESUME` 指定续训 checkpoint；不传时从 `yolo26x-seg.yaml` 初始化。
- ultralytics 自带 resume 逻辑依赖训练产物目录的隐式查找。

## Analysis

- 归档观察：使用默认隐式 resume 时，NPU 多卡训练启动不稳定。
- 判断：默认逻辑依赖隐式产物目录与 device 信息，在 NPU 多卡映射下可能解析错误；归档未提供逐行源码定位，不能把该推断当作唯一根因。
- 改为显式传入 checkpoint 绝对路径后，模型构造路径不再依赖实验名或隐式最近的 `last.pt` 查找。

## Change

- 通过 `NPU_RESUME` 环境变量传入 `last.pt` 的绝对路径，训练入口按以下方式构造模型：
  ```python
  model = YOLO(_resume) if _resume else YOLO("yolo26x-seg.yaml")
  ```
- 同时固定训练输出目录，避免实验名/目录变化使隐式查找失效；不依赖自动猜测的 checkpoint 位置。

## Verification

- 归档记录：显式传入 checkpoint 绝对路径后，断点续训路径正常启动。
- 证据级别：原始贡献者实测记录摘要；未公开完整训练日志、checkpoint 或对照实验数据，也没有给出默认 resume 失败的原始报错。

## Limits

- 仅覆盖归档的 YOLO/ultralytics 入口与 NPU 多卡环境；其他框架或其他版本的隐式 resume 需要单独验证。
- 显式绝对路径是稳定性规避方案，不代表已经定位 ultralytics 默认 resume 的全部内部原因；移动 checkpoint/目录后必须更新路径。
