---
type: Model Version Profile
id: <model>/<version>/profile
title: <模型名与版本> 版本概况
description: <这个版本基线是什么、验证环境、关键结果与边界>
model: <model-slug>
version: <version-slug>
official_release: <true|false>
status: <draft|reproduced|verified|deprecated>
tags:
  - <tag>
timestamp: 2026-12-22
---

# <模型名与版本> 版本概况

## 1. 版本身份

- **模型**：<模型名称/任务>
- **目录版本**：<version-slug>
- **官方原始版本/tag**：<有官方基线则写原始版本和链接；无法确认时写“未确认”，同时 base_verified=false>
- **定制后缀**：<custom.<变体>.r<N>，官方版写 无>
- **是否官方发布**：<是/否>
- **基线依据**：<官方发布页/标签/权重校验或维护者归档；不要用“参考了思路”代替基于某版本>
- **如果无法确认官方基线**：<为什么不能确认，使用 unversioned 的依据>

## 2. 验证环境

| 项目 | 本版本实际验证范围 |
|---|---|
| NPU 型号/数量/拓扑 | <公开可复现信息> |
| Host OS/内核 | <公开可复现信息> |
| Python | <版本> |
| CANN / 驱动 | <版本> |
| PyTorch / torch_npu | <版本> |
| 框架与自定义扩展 | <例如 mmcv、mx_driving 等真实版本> |
| 数据/权重 | <公开可复验的标识与校验；不可公开的写清边界> |

不把 CANN/驱动/框架版本拼进目录名；只在此处和经验 `verified_stack` 记录。

## 3. 关键结果

<按训练/推理和 CPU/NPU 侧概括已发布经验。每个数字给基线、数据集、轮次、脚本/阈值与统计口径；没有验证的结论不要写成结果。>

## 4. 知识导航

- 训练 CPU 侧：<相对链接到目录或 index>
- 训练 NPU 侧：
- 推理 CPU 侧：
- 推理 NPU 侧：
- 端到端案例：<case-studies/ 中案例链接>

## 5. 已知边界

- **已验证**：
- **仅观察/推断**：
- **未验证**：版本、硬件、并行策略、精度模式、指标。
- **使用风险与回滚**：
