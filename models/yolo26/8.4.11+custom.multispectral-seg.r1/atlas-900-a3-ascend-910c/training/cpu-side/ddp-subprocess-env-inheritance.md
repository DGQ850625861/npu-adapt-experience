---
type: Experience
kind: fix
id: yolo26/8.4.11+custom.multispectral-seg.r1/atlas-900-a3-ascend-910c/training/cpu-side/ddp-subprocess-env-inheritance
title: DDP 子进程找不到自定义 trainer：训练脚本主动注入 PYTHONPATH
summary: torchrun 拉起的 DDP 子进程无法导入自定义 trainer 模块时，在训练脚本内组装 PYTHONPATH 并通过环境变量显式传给子进程，而不是只依赖父 shell 或父进程的 sys.path。
model: yolo26
version: 8.4.11+custom.multispectral-seg.r1
target: atlas-900-a3-ascend-910c
stage: training
side: cpu-side
category: launcher
status: verified
tags: [ddp, pythonpath, env-inheritance, launcher]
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

- YOLO26 训练使用自定义 trainer 模块（模块名不公开），由 ultralytics 的 DDP/torchrun 路径拉起多卡训练。
- 自定义 trainer 随训练脚本提供，不在训练子进程默认的模块搜索路径中。

## Analysis

- DDP 会启动新的 Python 子进程；父进程中临时修改 `sys.path` 不会自动进入子解释器，只依赖外部 shell 的 `PYTHONPATH` 也不够稳健。
- 归档观察：子进程 import 自定义 trainer 失败；需要让训练脚本自行构造模块搜索路径，并确保该路径进入 torchrun 子进程的环境变量。

## Change

- 训练脚本在启动 DDP 前主动组装 `PYTHONPATH`，把自定义 trainer 所在目录加入其中，并通过环境变量注入子进程；不要只修改当前进程的 `sys.path`。
- 将路径组装与启动逻辑放在同一训练入口中，使直接执行脚本和 torchrun 多进程路径得到相同环境。

## Verification

- 归档记录：采用脚本内显式注入后，14 die DDP 训练能够正常拉起并完成训练。
- 证据级别：原始贡献者实测记录的摘要；公开材料未附完整启动脚本和训练日志。

## Limits

- 仅在 `stack_*` 所列归档环境验证；Python 3.10、ultralytics 或 torch/torch_npu 版本变化后，应复核 DDP 子进程环境传递与自定义模块导入路径。
- 本结论只解决模块搜索路径问题；若是扩展 ABI 不匹配、权限或依赖缺失导致的 import 失败，需要按对应根因单独排查。
