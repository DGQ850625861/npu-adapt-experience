---
type: Experience
kind: fix
id: smolvla/lerobot-0.5.2+custom.manipulation.r1/atlas-900-a3-ascend-910c/training/npu-side/searchsorted-bucketize-bf16-unsupported
title: aclnnSearchSorted 不支持 bf16，searchsorted/bucketize 需上抛 fp32
summary: NPU 的 searchsorted/bucketize kernel 报 error 161002/EZ1001（不支持 bfloat16）；兼容补丁将 bf16 输入上抛 fp32 后回写原 dtype，SmolVLA timestep 处理恢复正常；全量实验 step1 loss 相对误差 0.96% 通过 1e-2 阈值。
model: smolvla
version: lerobot-0.5.2+custom.manipulation.r1
target: atlas-900-a3-ascend-910c
stage: training
side: npu-side
category: operator
status: reproduced
tags: [searchsorted, bucketize, bfloat16, monkeypatch]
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

- SmolVLA 训练在 timestep 处理用到 `torch.bucketize`；bf16 输入在 NPU 上直接报错。
- 报错关键字：`the NPU aclnnSearchSorted kernel does not support bfloat16 (error 161002 / EZ1001)`。

## Analysis

- NPU 加速库的 SearchSorted kernel 不支持 bf16；torch 层的 searchsorted/bucketize 都会落到该 kernel。
- 上抛 fp32 计算不改变排序语义（取值顺序与比较结果一致），再把结果转换回原 dtype；这条只针对 torch 层入口，绕不过第三方库内直接调用加速库的场景。

## Change

- 新文件 `npu_compat.py` 安装幂等 monkeypatch（用 `_npu_bf16_patched` 属性防止重复安装）：
  - 包装 `torch.searchsorted` 与 `torch.bucketize`；
  - 输入为 bf16 时先转 float32 计算，再按原调用期望的 dtype 返回 bf16；
  - 保留原调用参数与返回值形状；非 bf16 输入直接走原函数。
- 归档未给出完整实现代码，复用时需自行补齐上述包装并验证 `right`、`side` 等参数及返回 dtype。

## Verification

- 归档记录：补丁后 SmolVLA 的 timestep 处理恢复正常；全量对齐实验 step1 loss 相对误差 0.96%，低于 1e-2，通过。
- 归档未给出直接对比日志来证明报错消失的完整前后输出，也未单独报告补丁对其他 bucketize 调用点的影响，因此保持 `reproduced`。

## Limits

- 补丁覆盖 torch 层入口；第三方库内直接调用加速库的场景不受保护。
- 升级 CANN 后若 kernel 支持 bf16，可移除补丁并复核数值。
