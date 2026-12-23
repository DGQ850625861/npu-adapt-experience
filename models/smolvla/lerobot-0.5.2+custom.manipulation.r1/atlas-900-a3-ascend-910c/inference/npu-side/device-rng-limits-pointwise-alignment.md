---
type: Experience
kind: fix
id: smolvla/lerobot-0.5.2+custom.manipulation.r1/atlas-900-a3-ascend-910c/inference/npu-side/device-rng-limits-pointwise-alignment
title: flow matching 逐点对齐受设备侧 RNG 限制：step1 作硬判定，后续步只看分布
summary: torch.normal(device=npu) 与 CUDA 的设备侧 RNG 不同；关闭 shuffle 的全量 500 步对齐平均相对误差 5.69%，其中 step1 以 0.96% 通过 1e-2 阈值，后续步不设逐点硬阈值。同平台换噪声流即产生 0.021~0.023 的 eef 差，random_noise 不作硬判定。
model: smolvla
version: lerobot-0.5.2+custom.manipulation.r1
target: atlas-900-a3-ascend-910c
stage: inference
side: npu-side
category: numerics
status: reproduced
tags: [rng, flow-matching, alignment, random-noise]
stack_npu: Atlas 900 A3 / Ascend 910C（单 die 评测）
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

- SmolVLA 推理为 flow matching 去噪：`torch.normal(..., device=npu)` 采样噪声参与输出。
- 验收试图复现 GPU 参考的逐 step 数值。

## Analysis

- CUDA 使用 Philox，NPU 使用 CANN RNG；同一 seed 在两个平台生成的设备侧噪声序列不同，不能假设逐 step 噪声一致。
- 归因实验：同平台换一次噪声流即产生 0.0211~0.0232 的 eef 差，与跨平台 random_noise 差异同量级，说明差异主体是噪声而不是适配本身。

## Change

- 验收分层：在不启用 shuffle 的全量 500 步对齐中，step1（可固定噪声路径）作硬判定；后续步只统计误差分布，random_noise 差异不作硬判定。

## Verification

- 全量 500 步对齐的平均相对误差为 5.69%；step1 为 0.96%，低于 1e-2，通过。
- 后续步误差随设备侧采样变化，不设逐点一致性硬阈值；同平台换噪声流的对照给出 0.0211~0.0232 的 eef 差。
- 证据为原始贡献者的归档实验，本仓库未独立复跑。

## Limits

- 该结论适用于依赖设备侧随机采样的模型（diffusion / flow matching）；确定性前向模型按 `../../training/npu-side/bf16-operator-residual-criteria.md` 中的残差口径验收。
- 本条只说明逐点噪声对齐不能作为跨平台硬指标，不代表所有后续步误差都属于可接受范围；归档也未提供逐步完整误差表，因此保持 `reproduced`。
