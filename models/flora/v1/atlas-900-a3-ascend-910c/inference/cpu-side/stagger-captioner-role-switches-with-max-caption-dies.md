---
type: Experience
kind: optimization
id: flora/v1/atlas-900-a3-ascend-910c/inference/cpu-side/stagger-captioner-role-switches-with-max-caption-dies
title: Captioner 错峰角色切换限制并发加载，8 die 从 35.45 降到 28.75 min，但收益不能全归错峰
summary: 8 die 动态标注中限制同时切入 Captioner 的 die 数，切换 21→4、加载 1168→590 die-s、墙钟 35.45→28.75 min；同一轮还修了预取线程 PNG level，未做析因实验，只能作为复现的配置级优化。
model: flora
version: v1
target: atlas-900-a3-ascend-910c
stage: inference
side: cpu-side
category: performance
status: reproduced
tags: [annotation, captioner, dynamic-role, staggering, loading, cpu-io]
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

- 场景：8 die 标注任务先做 TempSeg，队列积累后各 die 切换为 Captioner。动态调度若让全部 die 同时切换，每个 die 约 90 s 的模型加载期间无人继续供料。
- 8 die 启动分析记录约 23 次切换、加载总开销 1192 die-s、空闲约 23.3%。目标：错开角色切换，让一部分 die 继续生产 TempSeg，限制同时进入 Captioner 的 die 数。

## Analysis

- 吞吐取决于队列深度与角色容量。一次只让部分 die 进入 Captioner 可让模型加载与 TempSeg 生产重叠，减少“全员加载、无人供料”的空档。
- 实现是以文件 marker 记录当前 Captioner die，并用环境变量限制同时切入的数量；它是调度软约束，不是跨进程原子信号量。并发检查后再切换仍可能短暂超限，初始角色也不受该配额管理。
- 同一轮 35.45→28.75 min 的改动还修复了**预取线程仍以 PNG level 6 保存**的问题，使其与主保存路径一起使用 `FLORA_PNG_LEVEL=1`。没有“错峰×预取 PNG 修复”的 2×2 实验，不能把总改善全部归因给错峰。

## Change

- `tools/flora_dyn3_daemon.py` 增加 `FLORA_MAX_CAPTION_DIES`：**代码默认 0 表示关闭/保持旧动态行为**；显式设为正数（实验中为 4）时，只有活跃 `role_caption_die*` marker 少于配额才允许切入 Captioner。设 0 或删除变量可回退。
- 配额约束切换决策；同一改动还让 `tools/flora_dyn3_daemon.py` 的预取 PNG 写入读取 `FLORA_PNG_LEVEL`（默认 1），修复预取路径仍写 level 6 的不一致。
- 仅采用在 8 die 动态标注验证的配置；4 die 保持原策略，不要把正数配额当所有并行度的默认建议。

## Verification

- 同平台 8 die、111 条 WGO：35.45 min → **28.75 min（−18.9%）**，吞吐 187.9→231.7 条/h，生成占空 39.3%→48.3%，切换 **21→4**，加载 1168→590 die-s。相邻复核轮 28.40 min，切换 4、加载 592 die-s，趋势一致。
- 两轮输出 111/111，相对基线除 `elapsed_s` 外内容字段一致；没有语义 GT 验收。这里只证明流水线产出内容一致。
- 证据为原始贡献者的动态调度 `metrics.json`、worker 日志与输出对比；无独立复跑、无严格析因或重复方差。`FLORA_MAX_CAPTION_DIES` 的配额是软约束且与 PNG 预取修复同轮，因此标 `reproduced`。

## Limits

- 35.45→28.75 是“错峰 + 预取 PNG 级别修正”的配置级效果，不是错峰单项收益；不能把 28.75 min 的全部 −18.9% 归功于 `FLORA_MAX_CAPTION_DIES`。
- 报告把 `FLORA_MAX_CAPTION_DIES=4` 写成动态默认，实际代码默认是 0；使用该优化必须显式设置 4。
- 只验证 8 die；不能外推到 4 die、其他模型、数据集或宿主负载；2.14× 是整套 P2 配置相对 4 die 的动态累计值，不是本改动单因素收益。
- 该限制不是严格并发上限，竞争窗口仍可能超限；没有为强一致资源隔离提供保证。
