---
type: Experience
kind: fix
id: efficientsam3/unversioned+custom.evm-dctrl.r1/atlas-900-a3-ascend-910c/training/cpu-side/dataloader-bus-error-under-default-shm
title: 容器默认 64MB shm 下多 worker DataLoader Bus error，需显式加大共享内存
summary: 正式训练配置 num_train_workers=8 加载 1008² 图像时 dataloader worker 崩溃 Bus error；容器默认 /dev/shm 64MB 容量不足，--ipc host --shm-size=32g 解决
model: efficientsam3
version: unversioned+custom.evm-dctrl.r1
target: atlas-900-a3-ascend-910c
stage: training
side: cpu-side
category: environment
status: verified
tags: [training, dataloader, shm, bus-error, docker, container]
stack_npu: Atlas 900 A3 SuperPoD / Ascend 910C
stack_os: unknown
stack_python: unknown
stack_cann: 8.5.0
stack_driver: unknown
stack_torch: 2.7.1
stack_torch_npu: 2.7.1.post11
stack_framework: unknown
updated: 2026-12-29
---

## Context

- 场景：EfficientSAM3 定制变体正式 20 epoch 训练在 NPU 容器内启动，DataLoader 配置 num_train_workers=8、pin_memory=true、分辨率 1008。
- 触发条件：训练启动后 dataloader worker 进程崩溃；可搜索关键字：Bus error、DataLoader、shared memory、/dev/shm、shm-size、ipc host、num_workers、worker crash。
- 观察到的异常：worker 进程 Bus error 死亡导致训练启动失败；同一配置在宿机直跑不受影响，与容器默认 shm 配置强相关。

## Analysis

- 根因：容器默认 /dev/shm 仅 64MB，多 worker 经共享内存传递 1008² 张量批次超出容量，mmap 写越界触发 Bus error。
- 为什么早期未暴露：短程与冒烟阶段 worker 数少、运行时间短，共享内存占用未达上限；正式配置 8 worker 持续运行才显性化——配置升级会把环境隐患变成必现故障，迁移排期时环境项要按正式配置验证。
- 已排除假设：代码缺陷（同配置加大 shm 后全程无一崩溃）；数据损坏（报错点随机分布在不同样本上）。

## Change

- 容器启动统一加 `--ipc host --shm-size=32g`，与 driver/dcmi/npu-smi/设备节点挂载一起写入容器启动脚本与 SOP，不留手工记忆项。
- 通用动作：任何多 worker DataLoader 容器化，启动前检查 `df -h /dev/shm`；容量经验法则为 num_workers × batch × 单样本峰值张量 × 安全系数，不满足则加 shm 或 --ipc host。
- 替代方案（未采用）：降低 num_workers 或关闭 persistent_workers 减少占用，代价是数据吞吐下降，本场景数据供给实测仅 0.01s/step 不构成瓶颈，无需牺牲。

## Verification

- 修复后正式训练 20 epoch（181 step/epoch）一次通过，无 worker 崩溃；DataLoader Data Time 0.01s/step，数据供给不构成训练瓶颈。
- 证据级别：原始贡献者实测（故障复现 + 修复后全量训练通过）。

## Limits

- 在 Atlas 900 A3 容器 + torch 2.7.1 组合验证；K8s 等限制 shm 的运行环境（emptyDir medium: Memory）需按配额显式申请，不能直接 --ipc host。
- 与 `pythonpath-precedes-tbe-import-error-500001.md` 同属容器启动 SOP 项：教训必须固化在 docker run 启动脚本入口；docker exec 等绕过入口的用法需在 SOP 中显式标注风险。
