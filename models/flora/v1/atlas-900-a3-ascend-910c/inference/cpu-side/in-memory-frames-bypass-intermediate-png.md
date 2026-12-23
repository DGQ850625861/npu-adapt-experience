---
type: Experience
kind: optimization
id: flora/v1/atlas-900-a3-ascend-910c/inference/cpu-side/in-memory-frames-bypass-intermediate-png
title: Captioner 内存帧直传跳过临时 PNG 往返，静态 4+4 非同窗观测 30.12→27.32 min
summary: FLORA_INMEM_FRAMES=1 让解码后的帧按与 load_frames 相同的 resize 契约直接进 processor，省去中间 PNG 写回读与哈希；静态 4+4 非同窗观测 30.12→27.32 min、111/111 内容一致，但默认关闭且只验证单相机、空 instruction、batch=1。
model: flora
version: v1
target: atlas-900-a3-ascend-910c
stage: inference
side: cpu-side
category: data
status: reproduced
tags: [annotation, captioner, in-memory, png, preprocessing, cpu-io, experimental]
stack_npu: Ascend 910_9392 (A3 / 910C; 8 dies)
stack_os: Ubuntu 22.04 aarch64
stack_python: "3.11.14"
stack_cann: 8.5.0
stack_driver: 26.0.rc1
stack_torch: "2.11.0"
stack_torch_npu: "2.11.0"
stack_framework: Transformers 5.22.1; custom annotation pipeline
updated: 2026-12-23
---

## Context

- 场景：Flora Captioner 标注的预处理常把帧写为临时 PNG，再读回、算 SHA-256、解码、resize。即使把 PNG 设为快速无损级别，P2 后 CPU/IO 仍占 40.4%（5588 die-s），估计其中约一半是这段 PNG 往返。
- 目标：在 Captioner 单路推理中让解码后的 PIL 帧直接进入与磁盘路径相同的 processor 预处理，保留现有 path/size/几何契约，同时避免不必要的中间文件编码与读回。
- 该路径是实验性开关，不改变模型、权重或输出解析器。

## Analysis

- 中间 PNG 只承担“本地图像容器 + 尺寸/哈希清单”角色；processor 需要的是像素与 resize 后几何，不需要 PNG 压缩字节。因此可以直接传内存图像，但必须复用与 `load_frames` 完全一致的缩放契约，否则会改变视觉 token 数。
- 已实现路径：单相机 `max_pixels=262144`，三相机路径为 524288（整数截断）；同一 `int()` 截断、重采样与 prompt/processor 参数。receipt 仍保留 `path`/`size`，`png_sha256=''` 仅用于内存模式，不进入最终产出。
- 它只覆盖 `caption_single`、空 instruction、`FLORA_BATCH_SEGMENTS=1`、单主视频的 WGO 路径。非空 instruction、三相机、批量两段等组合不走该内存分支；尤其非空 instruction 仍调用 `load_frames(sample, root)`，期待磁盘 PNG，不能假设已支持。

## Change

- Captioner `batch_utils/pipeline.py` 增加 `FLORA_INMEM_FRAMES`：**默认 `0`**，设为 `1` 时启用 `_inmem_inputs(sample, frame_map, processor)`，从已解码的内存帧构造与原 `load_frames` 同契约的 inputs；关闭时完全走原 PNG 读写路径。
- 动态调度预取线程仍会把帧写到 PNG 缓存；最终组合配置中预取命中时仍可能读这些 PNG。因此“INMEM”不是全局关闭 PNG，而是单路主路径的免往返模式。
- 启用方式：`FLORA_INMEM_FRAMES=1`。回退：设回 0 或用原路径重启。

## Verification

- 静态 4+4、8 die、111 条：30.12→**27.32 min（−9.3%）**，吞吐 243.8 条/h，占空 51.1%，0 次切换，加载 587 die-s；P4、P45 各自 111 份产出分别与基线比较，除 `elapsed_s` 外字段一致（各 111/111）。
- 这两轮不是同一窗口的受控 A/B：30.12 轮宿主 load 约 45–66，27.32 轮约 50；且日志显示预取线程仍多次写 PNG（P4 75 次、P45 87 次），所以收益不是“完全消除 PNG”。
- 最终 P45 的 **26.23 min、253.9 条/h、占空 53.4%、切换 5、加载 592 die-s** 是“错峰动态 + INMEM + PNG level=1”的组合、宿主 load 76–86 且期间发生一次切换 OOM→exit42 重启；不能把这个最终数字当作 INMEM 单项收益。
- 证据为原始指标 JSON、worker 日志与 111 份输出比对；默认关闭、单轮观测、无独立复跑，因此 `reproduced`。

## Limits

- 仅验证单相机、空 instruction、`FLORA_BATCH_SEGMENTS=1`、单主视频；三相机、非空 instruction、batch=2、daemon 某些组合未覆盖，可能仍依赖磁盘 PNG。
- 预取线程仍写 PNG 缓存；不能宣称“零 PNG / 零磁盘 IO”，也不能把最终 26.23 min 全归 INMEM。
- 111/111 是产出内容自洽，不是人工 GT 语义准确率；没有独立复跑与方差。
- 默认 `FLORA_INMEM_FRAMES=0`，属于实验性限制路径；未覆盖的生产组合不应默认开启。
