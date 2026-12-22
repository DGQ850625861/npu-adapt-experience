---
type: Experience
kind: fix
id: flashocc/flashoccv2+custom.fisheye.r1/atlas-900-a3-ascend-910c/training/cpu-side/hccl-control-plane-vs-data-plane-hccs-misdiagnosis
title: HCCL 控制面与数据面混淆：HCCS 被误判为 TCP/RoCE
summary: HCCL_SOCKET_IFNAME 只控制控制面的 socket 建连，超节点数据面由 HCCL 自动选用 HCCS_SW；应通过 plog 的 transporttype 判断实际路径，不要用 RoCE 网卡状态推断 HCCS 不通。
model: flashocc
version: flashoccv2+custom.fisheye.r1
target: atlas-900-a3-ascend-910c
stage: training
side: cpu-side
category: collective
status: verified
tags: [hccl, hccs, supernode, plog, diagnosis]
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

- 2 机 × 16 die = 32 rank 多机训练出现控制面建连超时：
  ```text
  HcclAllReduce: Communication_Error_Get_Socket(EI0006): Getting socket times out
  ```
- 启动脚本误设 `HCCL_IF_BASE_NAME=<ROCE_PHY_IF>`，该 RoCE 物理网卡没有 IPv4 地址。
- 同时出现误导信号：`hccn_tool -i 0 -hccs_ping -g address <PEER_IP>` 返回 `ip address invalid`；`npu-smi info -t topo` 只显示本机 16 die；RoCE link 显示 DOWN。这些现象只能说明 RoCE 网络栈未初始化，不能据此判断 HCCS 数据面不通。

## Analysis

- HCCL 控制面负责 rank 注册、socket 建连、心跳，需显式指定有 IP 且可达的网卡：`HCCL_SOCKET_IFNAME=<BUSINESS_NET_IF>`、`HCCL_IF_IP=<LOCAL_IP>`。
- 数据面负责 AllReduce/AllGather 传输；HCCL 在超节点内按拓扑自动选择路径，优先级为 HCCS_SW > RoCE > TCP，不需要把数据面绑定到业务网。`HCCL_SOCKET_IFNAME` 不是数据面选路开关。
- 把控制面环境变量当成数据面配置、再由“RoCE 未初始化”推断“HCCS 不通”，是连锁误判的根因；`hccs_ping -g address` 依赖 RoCE，而 `npu-smi topo` 仅覆盖本机。

## Change

- 两台机器按业务网配置控制面，去掉无 IPv4 的 `HCCL_IF_BASE_NAME=<ROCE_PHY_IF>`；数据面保持自动选择。
  ```bash
  export HCCL_SOCKET_IFNAME=<BUSINESS_NET_IF>
  export HCCL_IF_IP=<LOCAL_BUSINESS_IP>   # 各节点设自身业务网 IP
  export HCCL_IF_BASE_PORT=<HCCL_BASE_PORT>
  export HCCL_BUFFSIZE=64
  export HCCL_CONNECT_TIMEOUT=7200
  export HCCL_EXEC_TIMEOUT=7200
  export TORCH_HCCL_ZERO_COPY=1
  ```
- 启动命令中分别设置 master/worker 的 `MASTER_ADDR`、`HCCL_IF_IP` 等 `<...>` 占位符。
- 排查时先取直接证据：在 plog 的 `transport_p2p` 日志检查 `transporttype`；跨机 die 用 `hccn_tool -i 0 -hccs_ping -g sdid <SDID>`，不要用 `address` 方式推断。

## Verification

- plog `transport_p2p.cc` 显示跨节点通信为 `transporttype[HCCS_SW]`；同卡双 die 另有 `transporttype[SIO]`。归档一次统计为 `1626 HCCS_SW`、`192 SIO`。
- 两台机器的物理 Super Pod ID 相同，确认属于同一超节点；控制面 socket 使用业务网配置后建连恢复。
- 证据级别：原始贡献者归档中的环境配置与 plog 记录；公开材料未附原始日志全文。

## Limits

- 仅在 `stack` 所列配置验证；其他拓扑、CANN/HCCL 版本或非超节点环境可能选择 RoCE/TCP，须用 `transporttype` 重新确认，不能直接套用 HCCS 假设。
- 控制面网卡必须实际可达且配置了 IPv4；若业务网本身不通，改数据面配置也无法修复 socket 超时。
- plog 是归档中的权威证据，但日志路径和字段在不同版本可能不同；其他集合通信的报错应先区分控制面还是数据面。相关训练 loss dtype 问题见 `HCCL allreduce kDouble`（`../npu-side/hccl-allreduce-kdouble-ce-loss-cast-float32.md`）。
