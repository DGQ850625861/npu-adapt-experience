---
type: Experience
kind: fix
id: flora/v1/atlas-900-a3-ascend-910c/inference/npu-side/dense-reward-w8a8-output-drift-keep-bf16
title: Rewarder dense 开启 W8A8 后 5/5 输出漂移，过程奖励保持 bf16、不要沿用 terminal 量化
summary: dense 过程奖励在 bf16 与 W8A8 下各自 100% 确定，但同输入跨精度 5/5 条都有字段变化、4/5 质量串改变、mean 最大下降 0.6503；没有 GT，不能叫“更不准”，但已足以建议 dense 保持 bf16、不要沿用 terminal 量化，尚未做代码级强制禁用。
model: flora
version: v1
target: atlas-900-a3-ascend-910c
stage: inference
side: npu-side
category: numerics
status: reproduced
tags: [rewarder, dense, process-reward, quantization, w8a8, determinism, guardrail]
stack_npu: Ascend 910_9392 (A3 / 910C; 1 die)
stack_os: Ubuntu 22.04 aarch64
stack_python: "3.11.14"
stack_cann: 8.5.0
stack_driver: 26.0.rc1
stack_torch: "2.11.0"
stack_torch_npu: "2.11.0"
stack_framework: Transformers 5.22.1; custom npu_quant
updated: 2026-12-22
---

## Context

- 场景：Flora Rewarder dense 过程奖励。每条 episode 有多个 16 s 滑窗，每个窗口要生成 32 位质量串、分段、worst/mean 与 rationale；它是 RL 后训练更常使用的奖励信号。
- terminal 的 W8A8 MLP 量化已能省显存，但 dense 的输出粒度更细、decode 占比更高。需要判断 terminal 的量化策略能否直接沿用到 dense。
- dense 原先只有 bf16 路径；为这次实验给 `dense_reward_npu.py` 增加了 `--quant {none,w8a8-mlp}`，默认 `none`，与 terminal 共用同一个 W8A8 实现。

## Analysis

- 两组内部都完全确定：bf16 与 W8A8 各跑 5 次独立进程，每次覆盖 5 条 episode×3 个窗口，即每精度 75 次窗口生成。两组各自的全字段、质量串、rationale 文本均 100% 一致。
- 因此同输入跨精度的差异不是采样随机性，也不是单次偶发；它是 W8A8 数值路径造成的确定性输出变化。
- 但这不等同于“精度变差”：没有人工 GT 或外部评分器，且 n=5；只能说在这些样本上输出漂移、且观察到的 mean 变化均不为正。方向上值得作为护栏，不能写成统计显著的准确率下降。

## Change

- 可执行的规避是保持 dense 的 bf16 路径：`--quant none`；生产驱动 `pipeline_end2end.sh` 的 dense 调用**不传** `--quant`。不要把 terminal 的 `--quant w8a8-mlp` 复制到 dense。
- dense 显式支持 `--quant w8a8-mlp` 仅用于这次定位/复测；它仍可被人工打开，并非代码层强制禁用。若开启，记录 `quant` 字段并单独做逐字段输出对照。
- **没有新增已落地的代码级拒绝或硬禁用**：默认 `none` 在实验前就已存在。因此本条是已复现的负向护栏，`status: reproduced`，不是“已修复并验证”的 `fix + verified`，也不是对 W8A8 算子的新实现。

## Verification

- 实验：5 条 episode、每条 3 个 16 s 滑窗、每精度 5 次独立进程，共 **150 次窗口生成**。每组日志确认 bf16 无 `[quant]`，W8A8 打印 `W8A8 MLP: 192 linears converted`；使用相同窗口/输入、greedy、单 die。
- 组内一致性：bf16 与 W8A8 各自的 worst/mean/fraction/segments/clips/quality/rationale 全部 **100%** 一致（每组 75 次生成）。
- 跨精度取各自第 1 次同输入运行：全字段完全相同 **0/5**（5/5 都有字段变化）；质量串全部相同 **1/5**；worst_score 相同 4/5，1 条从 2 降到 1。
- 5 条的 mean_score 差值为 **0、−0.1207、−0.1444、−0.6503、0**，平均 **−0.1831**，方向均 ≤0。最大偏移的一条从 1.8881 降到 1.2378；另一条质量串由含多个 3 的段变成更多 1。没有证据表明这是“更正确”的评分变化。
- 证据为原始贡献者的稳定性报告、汇总 JSON 与 10 份原始输出；无 GT、无独立复跑。

## Limits

- 只测了 5 条 dense episode、每条 3 窗口、greedy、bf16 基座；不能外推到全部 dense 数据、rubric、terminal 或 Captioner。
- 没有 GT，不能宣称“dense 量化导致准确率下降”或“系统性更悲观”是统计结论；能确认的是该批输入上确定性输出漂移。
- 没有受控的 dense 量化时延 A/B，`dense_wall.log` 的 247 s 是 bf16 4 副本证据，与量化无关；不要用它推断 W8A8 加速或变慢。
- 默认 `none` 不是硬性禁用；若强行开启，需要重新做任务级验证。terminal 的“7/300 近平局翻转”不能套用到 dense。
- 由于规避仅是沿用原默认值、没有新增可验证的代码修复，本条不标 `verified`；需要生产侧真正落地拒绝策略或更充分的任务级验证后再考虑升格。
