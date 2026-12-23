---
type: Experience
kind: optimization
id: flora/v1/atlas-900-a3-ascend-910c/inference/cpu-side/png-lossless-level-6-to-1-for-intermediate-frames
title: 标注中间 PNG 无损压缩级别 6→1，128 帧编码 68.26→16.48 s、8 die 端到端 39.95→35.45 min
summary: 中间帧 PNG 马上被读回解码，把 zlib 压缩从 PIL 默认 6 降到无损 1，128 帧编码 68.26→16.48 s、体积仅 +7%；8 die 111 条 39.95→35.45 min 且内容字段一致，但 PNG 字节哈希会变。
model: flora
version: v1
target: atlas-900-a3-ascend-910c
stage: inference
side: cpu-side
category: data
status: reproduced
tags: [annotation, captioner, png, zlib, cpu-io, intermediate-artifact]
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

- 场景：Flora Captioner 的数据生产流水线把视频帧写成中间 PNG，再由下游马上读回、解码、resize 并送 processor。8 die profile 中任务内 CPU/IO 占 41.8%，其中约 82% 来自 Captioner；一个 512 帧任务的 PNG 编码约 73 s，总任务约 145 s。
- 目标：降低中间 PNG 的纯 CPU 编码耗时。它们不是最终交付图片，且之后还要重新解码；若能保持像素完全一致并只小幅增加磁盘体积，就可减少压缩计算。

## Analysis

- PIL 保存 PNG 的默认 zlib 压缩级别是 6；中间帧生命周期很短，压缩得再小也会立刻被读回并解码。zlib level 1 仍是无损压缩，解码后的 RGB 像素不变，但压缩后的 PNG 文件字节流不同。
- 因此正确性不能检查 `png_sha256`（它是压缩文件字节哈希），应比较解码像素、最终标注字段与任务产出；快速压缩的代价只是临时文件体积增大。
- 收益只针对中间 PNG 写路径；最终交付物、人工归档或必须保留原 PNG 字节哈希的路径不适用。

## Change

- Captioner/TempSeg 的中间帧保存支持 `FLORA_PNG_LEVEL`，代码默认值为 **1**；设置 `FLORA_PNG_LEVEL=6` 可恢复 PIL 默认行为。
- `captioner/batch_utils/pipeline.py` 的并行与串行两处 `image.save(..., format='PNG', compress_level=...)` 都使用该值；动态调度的预取线程写 PNG 也使用同一设置。仅改压缩级别，不改 resize、processor 或模型。
- 不要把它理解成“所有 PNG 都改 level 1”：归档中的 vendor `exact_frame_serving.py` 仍固定 level 6，其他保存点若绕过上述路径仍保持原样。

## Verification

- 128 帧编码微基准：level 6 **68.26 s** → level 1 **16.48 s（4.14×）**，约 533→129 ms/帧，临时文件体积仅 **+7%**。这是编码微基准，不是端到端加速。
- 8 die、111 条 WGO 标注任务：**39.95→35.45 min（−11.3%）**，吞吐 166.7→187.9 条/h，角色切换 23→21，加载开销 1192→1168 die-s。
- 产出 111/111；与改动前对应输出逐文件比较，除耗时字段 `elapsed_s` 外内容字段一致。没有做语义 GT 人工评分，结论是流程与内容一致，不是标注准确率提升。
- 证据为原始贡献者归档的汇总指标与 111 份输出对比；未找到独立微基准脚本/逐次原始计时日志，端到端也是宿主状态未严格控制的单轮前后观测，因此保持 `reproduced`，无独立复跑。

## Limits

- 只验证该 8 die、111 条 WGO 配置与 `FLORA_PNG_LEVEL` 覆盖到的保存点；不能外推到任意 PNG 路径或其他数据集。
- 4.14× 是向量内编码微基准，不能乘到端到端；端到端主证据是 39.95→35.45 min。
- 无损指像素不变，不是 PNG 字节相同；`png_sha256` 与文件大小会变，依赖这些字段的缓存/校验需同步调整。
- `FLORA_PNG_LEVEL=6` 可回退；若下游保存最终交付 PNG，不应自动套用压缩级别 1。
