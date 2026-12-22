---
type: Case Study
id: <model>/<version>/case-studies/<case-slug>
title: <端到端案例标题>
description: <迁移/验证背景、最关键发现和结果摘要>
model: <model-slug>
version: <version-slug>
status: <draft|reproduced|verified|deprecated>
evidence_level: <bronze|silver|gold>
tags:
  - <tag>
timestamp: 2026-12-22
---

# <端到端案例标题>

## 1. 背景与范围

<任务、模型基线、目标环境、起始状态、公开边界。若为定制模型，说明是否确认官方基线；未确认用 unversioned+custom.*。>

## 2. 验证环境与数据口径

<硬件/拓扑、OS/CANN/驱动/torch/torch_npu/扩展、数据/权重清单与校验、指标版本与阈值。>

## 3. 迁移路线

<按时间线或阶段组织：先解决什么、为什么、哪些失败路线排除了。链接到叶子经验而不是复制全文。>

## 4. 关键证据

<保留必要的日志摘要、误差分布、指标/时序图；说明每张图的样本、单位、坐标轴与生成/统计口径。图表与附件放 `case-studies/assets/`。>

## 5. 结果

<基线 vs 结果、训练与推理分开、精度/性能/稳定性分别给口径。未测量或不可公开的项明确标注。>

## 6. 边界与复用建议

<哪些可以复用、哪些只适用于本环境、回滚策略、需向上游确认的事项。>

## 7. 关联经验

- <相对链接到 training/cpu-side 等叶子文档>
