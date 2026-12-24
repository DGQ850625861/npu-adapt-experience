---
type: Experience
kind: fix
id: efficientsam3/unversioned+custom.evm-dctrl.r1/atlas-900-a3-ascend-910c/training/cpu-side/set-seeds-scales-with-max-epochs
title: 训练种子随 max_epochs 缩放，短程试训无法对齐全量基线
summary: set_seeds 把种子放大 max_epochs 倍，3 epoch 有效种子 369 与 20 epoch 2460 不同，短程试训与全量基线的首轮指标对齐不成立，被误判为迁移精度损失
model: efficientsam3
version: unversioned+custom.evm-dctrl.r1
target: atlas-900-a3-ascend-910c
stage: training
side: cpu-side
category: launcher
status: verified
tags: [training, seed, reproducibility, alignment]
stack_npu: Atlas 900 A3 SuperPoD / Ascend 910C
stack_os: unknown
stack_python: unknown
stack_cann: 8.5.0
stack_driver: unknown
stack_torch: 2.7.1
stack_torch_npu: 2.7.1.post11
stack_framework: unknown
updated: 2026-12-24
---

## Context

- 场景：EfficientSAM3 定制变体训练迁移到 Atlas 900 A3 / Ascend 910C。计划先跑 3 epoch 短程试训做流程预演与 GPU/NPU 首轮指标对齐，再启动 20 epoch 全量训练。
- 触发条件：NPU 短程试训首个 epoch 指标（62.8921）与 GPU 全量基线首个 epoch 值（62.1617）相差 0.7304，量级远超评估侧已知的算子浮点噪声（同权重同输入确定性推理偏差约 1e-4），被初步误判为 NPU 迁移精度损失。
- 可搜索关键字：reproducibility、set_seeds、manual_seed、manual_seed_all、种子对齐、短程试训、epoch 对不上、首轮指标偏差。
- 前置事实：训练脚本、数据切片、dataloader 配置两侧一致；怀疑点最初集中在设备算子与 dtype。

## Analysis

- 根因：训练仓的 `set_seeds()` 在取得 base seed 后不是直接使用，而是执行 `seed_value = (seed_value + dist_rank) * max_epochs`。有效种子隐式依赖 `max_epochs`：base seed 123、单卡（dist_rank 为 0）时，3 epoch 试训的有效种子为 369，20 epoch 全量为 2460。两个运行的随机流从第 0 步就完全不同。
- 后果：短程试训与全量基线虽然在代码与配置上完全一致，实际却是两个随机数据顺序下的运行，epoch 级指标天然不可比。对齐失败不是设备差异，而是“以为对比的是同一配置，实际对比的是两个随机世界”。
- 证据：阅读训练仓 `train_utils.py` 的 `set_seeds()` 实现（约 L98 至 L112，公式位于 L104），代入 base seed 123 与 max_epochs 3/20 复算出 369 与 2460；NPU 全量训练日志中显式打印的有效种子与复算结果一致。
- 已排除假设：数据增强未固定（dataloader 配置两侧一致）；分布式 rank 混淆（单卡运行）；算子浮点实现差异（无法解释首轮 0.73 量级分歧，且同权重确定性推理的偏差仅 1e-4 量级）。

## Change

- 最小修复在方法层面而非代码层面：放弃“短程试训兼做对齐参照”的用法，预演（验证脚本能跑通）与对齐（证明精度无损）分离，对齐以同 max_epochs 的全量运行为准。
- 训练日志显式打印有效种子（如 MACHINE SEED: 2460），使任何两次运行的可比性可以直接从日志判断。
- NPU 侧补充 `torch.npu.manual_seed_all` 调用，覆盖多卡场景下全部设备的种子设置。
- 迁移清单增加 day-1 动作：grep 训练仓中 set_seeds 及 seed 相关实现，凡发现种子依赖 epoch 数、rank 或时间等隐式变量的，先记档再决定对齐策略。
- 取舍：未改动上游 set_seeds 公式本身（改动会破坏与既有基线记录的可比性），只在流程与日志层面收敛。

## Verification

- 对照：修正后以全量 20 epoch 两侧运行对比，最终指标偏差为 1e-3 量级（约 -0.0007），远小于种子错位造成的 0.73 首轮分歧。
- 结果：NPU 全量训练日志含有效种子记录，与 GPU 基线一致，对齐成立。
- 证据级别：种子公式为源码级证据（可直接复算）；首轮误判与修正后偏差为训练日志级证据；评估侧 1e-4 噪声基线来自同权重确定性推理对照。

## Limits

- 结论适用于“种子公式含 max_epochs 与 dist_rank 因子”的同类训练仓；判断方法（grep set_seeds 实现、复算有效种子）本身通用。
- 消除种子变量后，epoch 级指标仍含算子浮点噪声，双侧对齐应看最终聚合指标与趋势，不要求 epoch 逐步相等。
- 该公式对所有 max_epochs 不同的运行都生效，包括断点续训改变剩余 epoch 数的场景；续训对齐前需按新 max_epochs 复算有效种子。
- 回滚：本条经验不引入代码变更，流程动作（日志打印种子、grep 清单）可独立撤销，无回滚风险。
