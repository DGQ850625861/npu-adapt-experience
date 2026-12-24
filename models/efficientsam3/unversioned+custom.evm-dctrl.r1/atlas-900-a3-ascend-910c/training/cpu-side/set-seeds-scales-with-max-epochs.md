---
type: Experience
kind: fix
id: efficientsam3/unversioned+custom.evm-dctrl.r1/atlas-900-a3-ascend-910c/training/cpu-side/set-seeds-scales-with-max-epochs
title: 训练种子随 max_epochs 缩放，短程试训无法对齐全量基线
summary: set_seeds 把种子放大 max_epochs 倍，3 epoch 有效种子 369 与 20 epoch 2460 不同；种子错位的短程 ep1 train_all_loss 69.577 与对齐后的全量首轮不可比，曾被误判为迁移精度损失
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

- 场景：EfficientSAM3 定制变体训练迁移到 Atlas 900 A3 / Ascend 910C。计划先跑 3 epoch 短程试训做流程预演与 GPU/NPU 首轮训练损失对齐，再启动 20 epoch 全量训练。
- 触发条件：种子错位的 3 epoch 短程试训在 ep1 的 `train_all_loss` 为 69.577，比种子对齐后的 20 epoch 全量 GPU ep1 值 62.1617 高约 11.9%，被初步误判为 NPU 迁移精度损失。
- 可搜索关键字：reproducibility、set_seeds、manual_seed、manual_seed_all、种子对齐、短程试训、epoch 对不上、首轮指标偏差。
- 前置事实：训练脚本、数据切片、dataloader 配置两侧一致；怀疑点最初集中在设备算子与 dtype。

## Analysis

- 根因：训练仓的 `set_seeds()` 在取得 base seed 后不是直接使用，而是执行 `seed_value = (seed_value + dist_rank) * max_epochs`。有效种子隐式依赖 `max_epochs`：base seed 123、单卡（dist_rank 为 0）时，3 epoch 试训的有效种子为 369，20 epoch 全量为 2460。两个运行的随机流从第 0 步就完全不同。
- 后果：短程试训与全量基线除 `max_epochs`（3 与 20）外采用相同的代码与数据配置，实际却是两个随机数据顺序下的运行。把短程 ep1 的 `train_all_loss` 69.577 直接与全量 GPU ep1 的 62.1617 对比，会得到约 +11.9% 的差异假象；这是“以为对比的是同一配置，实际对比的是两个随机世界”，不能归因为 NPU 设备精度损失。
- 证据：阅读训练仓 `train_utils.py` 的 `set_seeds()` 实现（约 L98 至 L112，公式位于 L104），代入 base seed 123 与 max_epochs 3/20 复算出 369 与 2460；NPU 全量训练日志中的 `MACHINE SEED: 2460` 与复算结果一致。
- 其他已排除假设：数据增强未固定（dataloader 配置两侧一致）；分布式 rank 混淆（单卡运行）。
- 数值实现差异的边界：当前证据不支持算子浮点实现差异是这次误判的主要原因——同权重同输入确定性推理偏差约 1e-4，量级上无法解释种子错位带来的约 +11.9% 首轮训练损失差；但该证据不能完全排除数值实现差异对对齐后残余偏差（训练损失差与评估 `top1-IoU` 差）有贡献。

## Change

- 流程修复：放弃“短程试训兼做对齐参照”的用法，预演（验证脚本能跑通）与对齐（证明精度无损）分离，对齐以同 max_epochs 的全量运行为准。
- 代码修复：适配补丁 `npu_adapt.patch` 在训练仓 `train_utils.py` 的 `set_seeds()` 内加入了带双守卫的 `torch.npu.manual_seed_all` 调用，覆盖多卡场景下全部 NPU 设备的种子设置，该改动有实测支撑（见 Verification）。
- 日志复用：有效种子的 `MACHINE SEED` 日志行是上游 `set_seeds()` 自带，不是本次新增；直接复用该行（如 `MACHINE SEED: 2460`）即可从日志判断两次运行的有效种子是否一致。
- 迁移清单增加 day-1 动作：grep 训练仓中 set_seeds 及 seed 相关实现，凡发现种子依赖 epoch 数、rank 或时间等隐式变量的，先记档再决定对齐策略。
- 取舍：不修改上游 `set_seeds()` 的有效种子公式本身，避免破坏与既有基线记录的可比性；只在调用侧补 NPU 全设备种子设置，并把对齐流程收敛到同 `max_epochs` 的全量运行。

## Verification

- 指标口径：训练侧 `train_all_loss` 是训练日志中的原始损失值（越低越好，按日志原值报告，不是百分数）；评估侧是 13 张验证集图像的逐图 `top1-IoU` 均值（0–1 小数，越高越好）。两者不是同一指标。
- 种子错位对照（训练侧）：3 epoch 短程运行（有效种子 369）的 ep1 `train_all_loss` 为 69.577；种子对齐后的 20 epoch 全量运行（有效种子 2460）的 ep1 为 GPU 62.1617 / NPU 62.8921，GPU 与 NPU 的差值为 0.7304。把短程 69.577 直接对比 GPU 全量 62.1617 所得的约 +11.9% 不能当作迁移精度损失。
- 对齐后的训练侧最终值：20 epoch 全量运行的 ep20 `train_all_loss` 为 GPU 29.0742 / NPU 29.7460，NPU 比 GPU 高约 2.31%；训练损失并未完全一致。
- 对齐后的评估侧最终值：最佳 epoch（ep15）在 13 张验证集上的均值 `top1-IoU` 为 GPU 0.9068 / NPU 0.9061，差值为 -0.0007（NPU − GPU，绝对差而非相对百分比）。
- 代码生效：`npu_adapt.patch` 在 `train_utils.py` 的 `set_seeds()` 中加入的带双守卫 `torch.npu.manual_seed_all` 调用已用于后续全量训练（含干净数据轮）；日志中的 `MACHINE SEED: 2460` 生效且与复算一致。
- 证据级别：种子公式为源码级证据（可直接复算）；训练侧数值来自训练日志，评估侧数值来自验证集评估记录；均为原始贡献者实测，未独立复跑。对残余偏差，当前证据不能完全排除数值实现差异的贡献。

## Limits

- 结论适用于“种子公式含 max_epochs 与 dist_rank 因子”的同类训练仓；判断方法（grep set_seeds 实现、复算有效种子）本身通用。
- 消除种子变量不等于两侧数值完全一致：对齐后 ep20 的 `train_all_loss` 仍有约 +2.31% 相对差，评估侧最佳 epoch 的均值 `top1-IoU` 差约 -0.0007；不能对残差作单一归因，也不能仅凭量级排除数值实现差异的贡献。
- 该公式对所有 max_epochs 不同的运行都生效，包括断点续训改变剩余 epoch 数的场景；续训对齐前需按新 max_epochs 复算有效种子。
- 回滚：移除 `npu_adapt.patch` 在训练仓 `train_utils.py` 的 `set_seeds()` 中加入的带双守卫 `torch.npu.manual_seed_all` 调用即可恢复原种子设置行为；流程层的预演/对齐分离与 grep 清单可独立撤销。上游 `MACHINE SEED` 日志行是原有代码，不涉及新增或回滚。
