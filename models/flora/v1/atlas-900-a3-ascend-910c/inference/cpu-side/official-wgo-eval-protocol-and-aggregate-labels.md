---
type: Experience
kind: fix
id: flora/v1/atlas-900-a3-ascend-910c/inference/cpu-side/official-wgo-eval-protocol-and-aggregate-labels
title: 某版自研 WGO 评测 IoU/吸附/匹配偏差让 F1 虚高，改归档官方脚本并同时标清四种聚合口径
summary: 同一批 111 条预测在某版自研脚本中因 IoU 用普通并集、强制吸附 gold 边界和按 gold 贪心，三源等权 macro 被算到 57.53%；原样归档官方 eval_wgo.py 并按其跨度并集/边界扩展/全局贪心重算，官方 pooled micro 34.4458、pooled macro 46.4415、三源等权 macro 46.9740、micro 44.6769，旧值作废。
model: flora
version: v1
target: atlas-900-a3-ascend-910c
stage: inference
side: cpu-side
category: evaluation
status: verified
tags: [annotation, wgo, evaluation, iou, f1, protocol, fixed-script]
stack_npu: Ascend 910_9392 (A3 / 910C; 4 dies for the evaluated dyn4 run)
stack_os: Ubuntu 22.04 aarch64
stack_python: "3.11.14"
stack_cann: 8.5.0
stack_driver: 26.0.rc1
stack_torch: "2.11.0"
stack_torch_npu: "2.11.0"
stack_framework: Transformers 5.22.1; annotated by custom pipeline, evaluated by WGO official script
updated: 2026-12-23
---

## Context

- 场景：Flora Captioner 在 WGO111 上评测时序分割/字幕。需要把 NPU 适配后的预测与同一批 gold 比较，但评测实现曾被本地自研脚本替换/改写。
- 同一批预测在不同实现/历史来源下得到三源等权 macro F1 **57.53 / 46.44 / 46.44** 等互相冲突的结果；与官方脚本差约 10–12 个点。其中能明确追溯到 Lead 的 `verify_caliber.py`（普通并集、强制吸附、逐 gold 贪心）的是 57.53；不能把全部自研都概括为虚高。目标是统一为未修改的上游任务脚本，同时说清 pooled / 三源等权、micro / macro 是不同聚合。
- 这是 CPU 侧评测口径/实现错误，不是 NPU 算子缺陷，也不代表标注内容全部重新做过。

## Analysis

- 官方 `eval_wgo.py` 的定义：
  - IoU 用跨度并集：`intersection / (max(end)-min(start))`，不是普通区间并集；
  - 首段 `start` 置 0，末段 `end` 只允许向 gold 边界扩展、不收缩；
  - 所有候选对按 IoU 降序做全局一对一贪心。
- 自研版本中，一种强制把预测吸附到 gold 首末段、再按 gold 逐个选候选，相对任务定义多算 TP，三源等权 macro 被抬高到 57.53；另一种全局贪心其实相同但不做边界/吸附，得到 46.44，说明并非所有自研实现都“虚高”，而是口径混用与某些实现偏离。
- 只归档并采用官方原脚本才能固定协议；汇总仍要同时标 aggregation，不能拿 pooled macro 与三源等权 macro 互换。

## Change

- 将服务器原始 `eval_wgo.py` 原样取回归档，归档副本/服务器/交付件 SHA-256 一致（8700 B、213 行），不改一行；用它对同一批预测重算并保存 `official_*.json` 和权威重算记录。
- 报告采用四标签：pooled micro、pooled macro、三源（droid/galaxea/homer）等权 macro、三源等权 micro；不再使用 57.5 等无口径/错误实现数值。caption token-F1 只作为单列代理指标，仅统计 matched 段，不是 LLM judge。
- 回退/对照：旧自研数字不得再作为 headline；若未来改评测器，应保留版本/哈希与旧新对照，不能静默换尺。

## Verification

- 评估集：fla dyn4 的 **111/111** 预测、缺失 0，754 个 gold 段、924 个预测段；官方脚本给出 **TP/FP/FN=289/635/465**。
- 官方指标：**pooled micro 34.4458、pooled macro 46.4415**；三源等权 **macro 46.9740、micro 44.6769**。分源 micro 49.82/59.23/24.98，macro 51.62/58.27/31.03（droid/galaxea/homer）。
- 另一个自研 `recompute_f1.py`（普通并集、无吸附、全局贪心）给出 pooled macro 45.72、micro 34.21、三源 macro 46.44，micro 反而低于官方，支持“要统一协议”而不是“所有自研都偏松”。旧 57.5 被废弃。
- 主报告 v1.6 §1.3/§5.4 与官方重算记录已更新；证据为归档原始评测脚本、原始输出与独立复算，足以对“官方重算和报告纠正”标 `verified`，不表示所有历史交付件已清理。

## Limits

- 官方脚本是 WGO TempSeg 这一任务尺的协议选择，不证明 NPU≈GPU、论文复现协议或 Captioner 语义质量；token-F1 只是 matched 段代理，不是 LLM judge。
- 论文 50.3 的子集内聚合未说明到 macro/micro；用官方口径只能给有差异区间（约 −3.33 至 −5.62 分），不能挑一个数当“修复后的论文差”。
- 不宣称旧 57.5 是有效模型分、也不能说官方 pooled macro 46.44 错；它只是 pooled 口径。不同口径不可静默互换。
- 该经验不改变推理结果；任何在严格同集 68 条（参考路径成功产出、两边均无缺失）或全 111 标签（43 条缺失计零）上重算的数值必须重新标清分母，不能混用；不要把 68 条称为 OOM 子集。
