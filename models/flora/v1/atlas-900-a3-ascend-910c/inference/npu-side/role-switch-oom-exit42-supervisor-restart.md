---
type: Experience
kind: fix
id: flora/v1/atlas-900-a3-ascend-910c/inference/npu-side/role-switch-oom-exit42-supervisor-restart
title: 标注角色切换加载 OOM：gc/empty_cache 未恢复，exit 42 交 supervisor 新进程重启
summary: TempSeg→Captioner 切换时 1 die 实测申请 50.96 GiB、仅 41.34 GiB free 而 OOM；close 已有 gc/empty_cache 后仍发生，唯一被证实有效的是捕获 switch 加载失败、exit 42 由 supervisor 起新进程恢复。不等于根除 OOM，初始加载仍未受保护。
model: flora
version: v1
target: atlas-900-a3-ascend-910c
stage: inference
side: npu-side
category: environment
status: verified
tags: [annotation, role-switch, oom, npu-memory, supervisor, restart]
stack_npu: Ascend 910_9392 (A3 / 910C; 1 die and 8 dies)
stack_os: Ubuntu 22.04 aarch64
stack_python: "3.11.14"
stack_cann: 8.5.0
stack_driver: 26.0.rc1
stack_torch: "2.11.0"
stack_torch_npu: "2.11.0"
stack_framework: Transformers 5.22.1; custom annotation daemon
updated: 2026-12-23
---

## Context

- 场景：Flora 标注动态 daemon 会在同一个角色进程里从 TempSeg 切到 Captioner（或反向）。1 die 切换时设备总量 61.27 GiB、仅 41.34 GiB free（约 20 GiB 不可用）、PyTorch reserved=0，而新 Captioner 加载申请约 50.96 GiB 失败。日志不能证明那 20 GiB 一定是旧模型 allocator 缓存；后续还见过外部容器占用约 22.5 GB，来源可能相似但非同一事件。
- 原始 1 die 日志：`switching role tempseg -> caption` 后 `OutOfMemoryError: Tried to allocate 50.96 GiB (61.27 GiB total; 41.34 GiB free; 0 reserved by PyTorch)`；修复前进程直接 `rc=1`，supervisor 不重启，die 丢失。
- 目标：先显式释放缓存；如果切换加载仍 OOM，必须有可识别的非零退出码让宿主机 supervisor 用新进程隔离显存，而不是拖死整个副本。

## Analysis

- 修复前 1 die 日志已走过 `switch→session.close()`；`Session.close()` 本身会 `gc.collect()` 与 `torch_npu.npu.empty_cache()`，但 OOM 仍发生且日志显示 PyTorch reserved=0。后续修复后的 8 die 组合轮也仍出现一次切换 OOM，因此**不能把 gc/empty_cache 当已验证的预防或恢复机制**。
- 当同一进程 reload 失败时，最可靠隔离是重新起进程；所以新增专用退出码 **42**，supervisor 只在 `rc==42` 时以退避重启，其他退出码视为正常结束。这把一次性 OOM 从“副本死亡”变成“可恢复故障”。
- 该修复只覆盖 `switch()` 的加载分支。`run()` 初次 `load_session` 与 TempSeg 异常未纳入同一保护；2 die smoke3 的 OOM 是初始加载（rc=1、outputs=0），不能拿来支持“切换 OOM 已修”。

## Change

- `tools/flora_dyn3_daemon.py` 的 `switch(new_role)`：`session.close()` → `gc.collect()` → `torch_npu.npu.empty_cache()` → 清空 `self.session` → `load_session(new_role)`。`Session.close()` 在老版本已含 gc/empty_cache，旧 1 die 仍 OOM；这些清理不是已验证的疗效，真正新增可恢复性的是下面的退出码与 supervisor。
- 捕获切换加载异常：记录 `switch load failed ... exiting 42 for supervisor restart`，尽力关闭 session，再 `sys.exit(42)`。
- `tools/dyn3_supervisor.sh`：子进程退出后，仅当 `rc==42` 时递增重启计数并按 30/60/90/120 s 退避重启；其他退出码结束循环。回退是不启用该 daemon/恢复旧 supervisor（但不建议，会丢失恢复能力）。

## Verification

- 原始 1 die 复现：切换 `tempseg -> caption`，OOM 请求 **50.96 GiB**，total **61.27 GiB**、free **41.34 GiB**，栈为 `run→switch→load_session`，退出为 rc=1；修复前 supervisor 记录 `rc=1 restarts=0`。
- 修复后 8 die P45 组合轮（错峰 + INMEM + PNG level=1）：仍有一次 die0 切换 OOM，但日志改为 `switch load failed: OutOfMemoryError ... exiting 42 for supervisor restart`；supervisor 记录 `rc=42 restarts=0`，随后新进程启动并重新加载（约 21 s），该轮最终 **111/111** 输出、整批 supervisor 以 rc=0 结束。
- 另一条 8 die `27.32 min` 轮未触发重启（8 个 supervisor rc=0/restarts=0）；后续最快/最优观察为 26.23 min 组合轮，包含一次恢复（27.32 min 一轮实际更长），不能把速度改善归给本 fix。
- 证据为原始贡献者 worker/supervisor 日志与指标；无独立复跑。范围限“switch 内 load 失败可恢复”时 `verified`。

## Limits

- 不是零 OOM、不是泄漏根除：P45 仍有切换 OOM，只是被 exit 42 + supervisor 重启消化；会付重载时间和状态丢失。
- 初始 `run()` 的 `load_session` 仍裸调用，OOM 会以 rc=1 退出且 supervisor 不重启；TempSeg 阶段的 OOM/异常也未按连续失败升级。这两条不在此修复内。
- 2 die smoke3 的失败是启动加载 OOM，不是 `switch`；不能混写成 2 die 切换 OOM 已被修复。
- 依赖 supervisor 与可领取的共享队列；只有某个外部编排真正处理 rc=42 时才有恢复保证，不适用于任意直接运行 daemon 的场景。
