---
type: Experience
kind: fix
id: smolvla/lerobot-0.5.2+custom.manipulation.r1/atlas-900-a3-ascend-910c/training/npu-side/bf16-operator-residual-criteria
title: bf16 前向跨平台残差口径（固定噪声 L1 3.55e-3）
summary: 固定噪声、同权重下跨平台 L1=3.55e-3；同噪重复推理 L1=0，eef 位置差 0.0057<0.02、夹爪开合匹配 99.8%≥99%。250k 权重覆盖的跨平台 L1=0.0190 与 GPU 对照 0.0178 同量级，是该实例高于固定噪声阈值的独立口径，不能混作通过。
model: smolvla
version: lerobot-0.5.2+custom.manipulation.r1
target: atlas-900-a3-ascend-910c
stage: training
side: npu-side
category: numerics
status: reproduced
tags: [bf16, numerics, alignment-criteria, determinism]
stack_npu: Atlas 900 A3 / Ascend 910C（4 die 训练）
stack_os: Ubuntu 22.04 aarch64
stack_python: "3.12"
stack_cann: "9.0.0"
stack_driver: unknown
stack_torch: "2.8.0"
stack_torch_npu: 2.8.0.post5
stack_framework: lerobot 0.5.2
updated: 2026-12-23
---

## Context

- SmolVLA（VLM 基座 SmolVLM2-500M）bf16 前向的跨平台对齐验收需要明确、可复核的残差口径。

## Analysis

- 固定噪声、同权重下跨平台输出 L1=3.55e-3；该数值与 bf16 算子的舍入和累加顺序差异方向一致，但没有做逐算子隔离，不能把全部差异直接归因到某一算子。
- 同噪重复推理 L1=0，说明该设置下 NPU 结果可重复，排除了重复运行间的设备侧随机差异（随机噪声因素见推理侧 `../../inference/npu-side/device-rng-limits-pointwise-alignment.md`）。

## Change

- 验收口径分层：固定噪声 bf16 前向以 L1 < 1e-2 作为参考线；端到端以 eef 位置差 < 0.02、夹爪开合匹配率 ≥ 99% 作检查。
- 250k 权重覆盖等另一实例需单独记录误差，不套用固定噪声前向的 1e-2 线冒充通过。

## Verification

- 固定噪声前向 L1=3.55e-3；同噪重复推理 L1=0。
- eef 位置差 0.00570 < 0.02；夹爪开合匹配 99.8% ≥ 99%。
- 250k 权重覆盖的跨平台 L1=0.0190 高于 1e-2，GPU 对照为 0.0178，两者同量级；该实例不满足固定噪声阈值，原文也没有解释两者可共用同一阈值。
- 证据为原始贡献者的归档数据；阈值依赖本栈实测，未做多随机种子、多 checkpoint 统计，因此保持 `reproduced`。

## Limits

- 口径只在所列软件栈与权重上观察；更换精度策略（开 AMP）或升级 CANN 后需重新标定阈值。
- 固定噪声、同噪重复推理、250k 权重覆盖和端到端 eef 是不同口径，不能互相替代或拼接成统一“通过”结论。
- 严格逐点全链对齐还受设备侧噪声采样限制，需按 `../../inference/npu-side/device-rng-limits-pointwise-alignment.md` 的口径分层判定。
