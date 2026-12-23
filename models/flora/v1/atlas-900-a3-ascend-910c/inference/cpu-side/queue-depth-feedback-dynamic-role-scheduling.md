---
type: Experience
kind: optimization
id: flora/v1/atlas-900-a3-ascend-910c/inference/cpu-side/queue-depth-feedback-dynamic-role-scheduling
title: Captioner 角色从静态分片改为队列深度反馈双向调度，276.0→81.3 min 但 die 数从 3 变 4
summary: 动态 daemon 按队列深度、在飞任务和冷却决定 die 在 TempSeg 与 Captioner 间双向切换；归档 run 从 B2 静态 276.0 min 降到 81.35 min、111/111，但同时增加 die、由排空后串行改为边产边消，不能把 −70.5% 全归调度。
model: flora
version: v1
target: atlas-900-a3-ascend-910c
stage: inference
side: cpu-side
category: performance
status: reproduced
tags: [annotation, dynamic-scheduling, queue-depth, role-switching, tempseg, captioner]
stack_npu: Ascend 910_9392 (A3 / 910C; B2 static 3 dies, dynamic v3 4 dies)
stack_os: Ubuntu 22.04 aarch64
stack_python: "3.11.14"
stack_cann: 8.5.0
stack_driver: 26.0.rc1
stack_torch: "2.11.0"
stack_torch_npu: "2.11.0"
stack_framework: Transformers 5.22.1; custom annotation pipeline
updated: 2026-12-23
---

## Context

- 场景：Flora 标注的 TempSeg 切段与 Captioner 字幕是两类负载。静态分片把角色固定到 die，队列供给变化时会产生严重长尾：归档 B2 中 TempSeg 单 die 约 99 min，而 3 个 Captioner 分片分别约 177 / 5.4 / 30.7 min。
- 目标：让每个 die 根据另一侧队列是否有工作动态在 TempSeg 和 Captioner 间切换，使早完成的 die 去消化积压，而不是等静态分片的固定归属。
- 本条的改动落在主机侧调度 daemon/launcher/supervisor，不是 NPU 内核。

## Analysis

- v3 `flora_dyn3_daemon.py` 每轮读取 `queue_ready`、排队长度、是否冷却及在飞任务：
  - TempSeg 侧在 `seg_done >= CAP_DEPTH`、未冷却、`queue_ready > 0`，且未超过 `FLORA_MAX_CAPTION_DIES` 配额时允许切入 Captioner；
  - Captioner 连续空闲至少 2 轮、冷却结束且 TempSeg 有任务（`ts_q > 0`），并同时满足 TempSeg 无在飞任务（`fly == 0`）或积压 ≥8 时允许切回；
  - 两个方向都有冷却时间，空且无在飞任务时正常退出；加载 OOM/失败以退出码 42 交 supervisor 启新进程。
- 旧 B2 是静态角色、先把 TempSeg 排空再跑 Captioner；v3 是 4 个 worker 的双向、并发重叠。所以记录中的大幅降低是“调度策略 + 多一个 die + 重叠”共同结果，不是单变量调度。
- 冷却实际读取的是 `FLORA_SWITCH_COOLDOWN_TC` / `FLORA_SWITCH_COOLDOWN_CT`（默认 600 s）；`dyn3_supervisor.sh` 导出的 `FLORA_SWITCH_COOLDOWN` 并不被 daemon 读取，改错变量不会生效。

## Change

- 使用 `tools/flora_dyn3_daemon.py`、`tools/dyn3_launch.sh`、`tools/dyn3_supervisor.sh` 这组 v3 调度三件套；角色不再永久绑定某个 die，而由队列深度反馈决定。
- 常用旋钮：`FLORA_CAP_DEPTH`（默认 4）控制切入 Captioner 的 TempSeg 完成量门槛；`FLORA_SWITCH_COOLDOWN_TC/CT`（默认 600）控制两方向冷却。若设 supervisor 里的 `FLORA_SWITCH_COOLDOWN` 需要先修其传递，否则不会生效。
- 需要保持队列有可领取工作且各自有在飞状态；调度器只决定角色，不改变模型输入/输出格式。

## Verification

- 静态 B2：3 die 分片，全量日志从 01:41:30Z 到 06:17:29Z = **16559 s / 276.0 min**，111/111。
- 动态 v3：4 个 worker 从 08:54:52 到 10:16:13 = **4881 s / 81.35 min**；各 worker `switches` 7/5/4/4，总 **20 次**；segmented 21/45/11/34=111，captioned 46/30/26/9=111，产出 111/111。算术上 16559/4881≈**3.393×**（按分钟展示值 276.0/81.3 计算为 3.395×），墙钟差 −70.5%。
- 两条 run 的产出 111/111，内容除 `elapsed_s` 外一致；这是流水线产出内容一致，不是人工语义精度。
- 同一时期双侧仍在 batch_utils parity 事故窗口；B2 的启动/设备绑定命令未归档，die 数只有报告口径可据。证据为原始贡献者日志与报告，无独立复跑。

## Limits

- die 数从 3 增到 4，仅硬件增加理论最多约 1.33×；再加上静态/动态重叠方式不同，不能把 −70.5% 或 3.393× 写成“调度算法单项收益”，也不能说调度让单请求变快。
- 只有该静态 B2 与 v3 两组单次归档 run，无重复方差、无同 die 数同代码态 A/B；B2 设备绑定未从原始启动命令独立确认，parity 窗口限制因果解释。
- 产出的 `elapsed_s` 除外一致不等于语义准确率；不能引用无日志的 v3.1 106 min、后续多因素 −24.4% 或旧 30 条 10 min 当本条证据。
- 该实现依赖队列、marker、角色冷却和 supervisor；任何配置变化都应重新测长尾/吞吐，而不是盲抄队列阈值。
