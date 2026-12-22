---
type: Experience
kind: fix
id: flashocc/flashoccv2+custom.fisheye.r1/atlas-900-a3-ascend-910c/training/cpu-side/multinode-nfs-symlink-data-path-fix
title: 多机训练 FileNotFoundError：容器符号链接 + NFS 未挂载
summary: 多机训练 worker 的 FileNotFoundError 可能来自宿主机 NFS 因 nofail 被静默跳过；容器内符号链接最终指向本地空盘，应先逐层验证宿主挂载再重建容器。
model: flashocc
version: flashoccv2+custom.fisheye.r1
target: atlas-900-a3-ascend-910c
stage: training
side: cpu-side
category: data
status: verified
tags: [multinode, nfs, symlink, docker, data-path]
stack_npu: Ascend 910C
stack_os: unknown
stack_python: unknown
stack_cann: 8.5.0
stack_driver: 26.0.rc1
stack_torch: "2.1"
stack_torch_npu: "2.1"
stack_framework: unknown
updated: 2026-12-22
---

## Context

- 2 节点 × 16 die = 32 进程训练；master（rank 0–15）正常加载数据，worker（rank 16–31）报：
  ```text
  FileNotFoundError: failed to read image: <SYMLINK_PATH>/<SAMPLE_ID>/...
  ```
- pkl 中保存绝对路径 `<SYMLINK_PATH>/...`；master 上该路径可 `ls`，worker 上为空或不存在。
- 容器镜像自带 `<SYMLINK_PATH>` 到 `<HOST_MOUNT_POINT>/<DATA_SUBDIR>` 的符号链接，docker 仅 bind mount `<HOST_MOUNT_POINT>`。

## Analysis

- 访问链为：pkl 绝对路径 → 镜像内符号链接 → 宿主机 bind mount `<HOST_MOUNT_POINT>` → 宿主机 NFS 挂载。任一层断裂都会表现为文件不存在。
- master 的 `<HOST_MOUNT_POINT>` 实际是 NFS；worker 的 `/etc/fstab` 虽配置了 NFS，但启用了 `nofail`，开机时挂载失败被静默跳过，挂载点变成 ext4 本地空盘。
- 因此不是 pkl 路径写错，也不是缺少 `-v <MIRROR_DATA_ROOT>:<MIRROR_DATA_ROOT>`；容器镜像已提供符号链接，关键是宿主挂载点是否为预期 NFS。

## Change

- 在有问题的 worker **宿主机**逐层确认；以下 `<...>` 均替换为实际路径：
  ```bash
  grep <HOST_MOUNT_POINT> /etc/fstab
  mount | grep <HOST_MOUNT_POINT>       # 空 = 未挂上
  df -hT <HOST_MOUNT_POINT>             # ext4 = 落到了本地盘
  ```
- 若确认挂载点是本地空盘且数据已另处保留，卸载后手动挂载 NFS（需相应权限）：
  ```bash
  umount <HOST_MOUNT_POINT>
  mount -t nfs <NFS_SERVER>:<NFS_EXPORT> <HOST_MOUNT_POINT>
  ls <HOST_MOUNT_POINT>/<DATA_SUBDIR>/ | head -5
  ```
- 重建 worker 容器，使该挂载点进入容器挂载命名空间；容器内验证符号链接与数据：
  ```bash
  docker stop <CONTAINER_NAME> && docker rm <CONTAINER_NAME>
  bash <START_SCRIPT_PATH>                 # 重建/启动容器
  docker exec <CONTAINER_NAME> readlink -f <SYMLINK_PATH>
  docker exec <CONTAINER_NAME> ls <SYMLINK_PATH>/ | head -5
  ```
- 预防：关键训练数据不要在 fstab 使用静默降级的 `nofail`，或在启动脚本中检查 `mount`/`df -hT`，失败即停止。

## Verification

- 修复并重建容器后，worker 正常加载数据，无 `FileNotFoundError`；标注文件条数符合预期，32 个进程正常进入训练循环。
- 容器内 `readlink -f <SYMLINK_PATH>` 指向 `<HOST_MOUNT_POINT>/<DATA_SUBDIR>`，`ls` 可见真实数据。
- 证据级别：原始贡献者实测记录；公开材料未附原始日志或具体内部路径。

## Limits

- 仅在 `stack` 所列节点/容器环境验证；其他存储类型、systemd 自动挂载配置或非 Docker 运行时需按相同链路重新排查。
- `umount`、`mount` 和重建容器会改变系统状态，必须确认挂载点无其他进程使用且数据有备份；无权限时交由系统管理员处理。
- 该结论针对宿主机/NFS 数据链路；若挂载与数据路径正常，应转查文件清单或读权限。HCCL 相关多机问题另见 `HCCL 控制面/数据面排查`（`hccl-control-plane-vs-data-plane-hccs-misdiagnosis.md`）。
