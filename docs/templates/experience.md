---
type: Experience
id: <model>/<version>/<training|inference>/<cpu-side|npu-side>/<experience-slug>
title: <可检索的标题：对象 + 现象/根因>
description: <一句话摘要：在什么场景触发什么，做了什么修复>
model: <model-slug>
version: <version-slug>
stage: <training|inference>
side: <cpu-side|npu-side>
domain: <autograd|collective-communication|data-pipeline|dtype|framework|launcher|numerics|ops|runtime|other>
severity: <low|medium|high|critical>
status: <draft|reproduced|verified|deprecated>
tags:
  - <tag>
verified_stack:
  npu: <型号、数量与拓扑，或 未记录>
  os: <公开可复现的 OS/内核或 未记录>
  python: <版本或 未记录>
  cann: <版本或 未记录>
  driver: <版本或 未记录>
  torch: <版本或 未记录>
  torch_npu: <版本或 未记录>
  framework: <相关框架/扩展与版本，或 未记录>
timestamp: 2026-12-22
---

# <标题>

## 1. 适用范围与结论

- **模型/版本**：
- **阶段与主侧**：<training|inference> / <cpu-side|npu-side>
- **一句话结论**：
- **验证状态**：<draft|reproduced|verified|deprecated>
- **未验证边界**：

## 2. 现象与最小复现

### 现象

<出现阶段、频率、原始错误关键行；日志脱敏后放代码块。>

### 最小复现或观察条件

<配置、输入形状、dtype、规模/拓扑、命令或脚本骨架。>

## 3. 排查过程与证据

- **事实**：<直接观察>
- **曾怀疑/排除**：<为什么排除>
- **根因**：<机制解释；未确认则明确写推断>
- **关键证据**：<日志变化、最小实验、对照、数值/分布/测量>

## 4. 修复或规避

<最小改动、命令/代码骨架、为何有效、对精度/性能的影响。>

```text
<修复前 / 修复后最小差异，或复现命令>
```

## 5. 验证

- **基线/对照**：<权重、数据、脚本版本与只改的变量>
- **规模与口径**：<轮次/样本/指标阈值/计时边界>
- **结果**：<表格或列表，禁止无口径的提升数字>
- **未复测/未覆盖**：

## 6. 边界与回滚

- **适用边界**：
- **可能失效的环境或版本**：
- **回滚方式与风险**：

## 7. 关联材料

- <引用版本 profile、其他经验、case study、公开上游链接；必须验证相对路径。>
