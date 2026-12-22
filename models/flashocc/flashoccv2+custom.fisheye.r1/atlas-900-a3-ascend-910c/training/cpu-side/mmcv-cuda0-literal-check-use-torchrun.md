---
type: Experience
kind: fix
id: flashocc/flashoccv2+custom.fisheye.r1/atlas-900-a3-ascend-910c/training/cpu-side/mmcv-cuda0-literal-check-use-torchrun
title: NPU 单卡训练 launcher=none 必败：mmcv 硬编码校验 cuda:0 字面量
summary: mmcv 的 MMDataParallel 对单卡设备硬编码 cuda:0 比较，NPU 单卡走 --launcher none 会报错；改用单进程 torchrun + --launcher pytorch 走分布式封装。
model: flashocc
version: flashoccv2+custom.fisheye.r1
target: atlas-900-a3-ascend-910c
stage: training
side: cpu-side
category: launcher
status: verified
tags: [mmcv, torchrun, single-card, device-mapping]
stack_npu: Ascend 910C (A3, aarch64)
stack_os: unknown
stack_python: unknown
stack_cann: 8.0.RC3
stack_driver: unknown
stack_torch: "2.6"
stack_torch_npu: unknown
stack_framework: mmcv + mmdet3d
updated: 2026-12-22
---

## Context

- 场景：mmdet/mmcv 在 NPU 上做单卡训练或冒烟，入口使用 `--launcher none`，走 `MMDataParallel`。
- 模型已 `.npu()`，参数位于 `npu:0`，进入 train step 前仍报：
  ```text
  RuntimeError: module must have its parameters and buffers on device cuda:0 (device_ids[0])
  but found one of them on device: npu:0
  ```
- 触发条件：`launcher=none`，模型经 `MMDataParallel(model.npu(gpu_ids[0]), device_ids=gpu_ids)` 封装。

## Analysis

- mmcv 的 `mmcv/parallel/data_parallel.py` 中，`MMDataParallel` 路径将设备与字面量 `cuda:0` 比较，不识别 `npu:0`。
- `torch_npu` 能映射常用 API 与集合通信后端，但不会改写这类字符串/字面量设备判断。
- `MMDistributedDataParallel` 没有该字面量校验，且 `init_process_group` 在 torch_npu 中映射到 HCCL；因此单进程 torchrun 走分布式包装可绕过，无须修改 mmcv 源码。

## Change

- NPU 单卡也使用 `torchrun --standalone --nproc_per_node=1` 加 `--launcher pytorch`。
  ```bash
  export HCCL_WHITELIST_DISABLE=1
  export ASCEND_RT_VISIBLE_DEVICES=0
  export MASTER_ADDR=127.0.0.1 MASTER_PORT=29688
  torchrun --standalone --nnodes=1 --nproc_per_node=1 \
    tools/train.py --config <config> --launcher pytorch \
    --work-dir <writable-dir>/smoke_run \
    --cfg-options runner.max_iters=50
  ```
- 不改用户模型代码，也不修改 mmcv；入口需支持 `--launcher pytorch`（参数名以实际脚本为准）。
- 复跑前确认单进程已退出、`MASTER_PORT` 已释放；通过 `docker exec` 传递长命令时，把 `--cfg-options` 覆盖串展平为单行，避免换行被 shell 当成命令分隔符。

## Verification

- 归档记录：Ascend 910C 单卡以上命令跑通 50 iter，无该类 `cuda:0` 报错；单进程 HCCL 初始化正常。
- 证据级别：原始贡献者实测记录；公开材料未附原始训练日志。
- 判据：同样的 `launcher=none` 失败栈保留为反例；切换单进程 torchrun 后能进入训练循环并完成约定的 smoke iterations。

## Limits

- 仅在 `stack` 所列环境及 mmcv 字面量校验实现上验证；其他 mmcv/mmdet 版本若已改为通用设备判断，不一定会触发。
- 本结论针对单卡封装校验，不代表其他分布式错误会消失；仍须检查端口占用、设备可见性和启动参数。
- 50 iter 冒烟只能证明该 launcher 路径可用，不能证明长时间训练精度或稳定性。
