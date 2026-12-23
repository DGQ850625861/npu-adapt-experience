---
type: Experience
kind: fix
id: flora/v1/atlas-900-a3-ascend-910c/inference/cpu-side/prefetch-future-failure-does-not-cancel-remaining-jobs
title: Rewarder 预取 prepare 抛异常后仍补投下一集，避免后续任务级联 KeyError
summary: 原循环要等当前 future 的 result 成功后才预取下一集，一条坏视频使 pending 缺项，下一轮 pop(n-1) 抛 KeyError 把余下任务全标失败；改为先补投下一集再取当前结果，坏一条时 ok=3、failed=1，其余正常。
model: flora
version: v1
target: atlas-900-a3-ascend-910c
stage: inference
side: cpu-side
category: data
status: verified
tags: [rewarder, prefetch, exception, future, robustness, data-pipeline]
stack_npu: Ascend 910_9392 (A3 / 910C; 1 die)
stack_os: Ubuntu 22.04 aarch64
stack_python: "3.11.14"
stack_cann: 8.5.0
stack_driver: 26.0.rc1
stack_torch: "2.11.0"
stack_torch_npu: "2.11.0"
stack_framework: Transformers 5.22.1
updated: 2026-12-23
---

## Context

- 场景：Flora Rewarder terminal 批量推理用线程池预取视频帧准备（`prepare`）。预取队列 `pending[n]` 保存第 n 集的 future；主循环逐集取上一项结果，同时希望始终有下一项在准备。
- 一条坏输入（归档实验为第 2 条视频不存在，`FileNotFoundError`）不应让同一进程里余下的正常任务全失败。原实现出现异常后，本进程余下循环取不存在的 future，持续 `KeyError` 并级联失败；`--resume` 会重试失败记录，但坏集本身仍会失败。

## Analysis

- 旧顺序是 `pending.pop(n-1).result()`，只有成功后才 `pending[n]=submit(prepare,jobs[n])`。当前 future 抛异常会直接跳到本集异常处理，下一集未提交；再进下一轮时 `pending.pop(n-1)` 找不到键。
- 正确顺序是先取出当前 future、在等待其结果之前就提交下一集；无论当前是否异常，下一集都已存在。`fut is None` 时以 `prepare(job)` 同步回退，便于无预取或异常后的单步路径。
- 这是预取优化引入的健壮性 bug；修复只阻止级联失败，不会让坏集变成功，也不自动重试缺失文件。

## Change

- `rewarder/batch_utils/terminal_reward_npu.py` 保持池化预取，但调整提交时序：

```python
fut = pending.pop(n - 1, None) if pool is not None else None
if pool is not None and n < len(jobs):
    pending[n] = pool.submit(prepare, jobs[n])
if fut is not None:
    collage, idx, inputs = fut.result()
else:
    collage, idx, inputs = prepare(job)
```

- 逐条 `try/except` 把当前集记为 error 并继续；最后 `failed>0` 仍返回非零。该改动不增加自动重试坏数据，也不改变预取/推理并行度。

## Verification

- 原始 `bad_test.log`：4 集任务，第 2 条视频不存在 → `FileNotFoundError`；第 3、4 条仍完成，最终 **`ok=3 failed=1`**。同目录输出 JSONL 也确认 rr_001 OK、rr_002 ERROR、rr_003 OK、rr_004 OK；异常栈的 `terminal_reward_npu.py line 213` 与当前源码一致。
- 代码与 `production_patch/terminal_reward_npu.py` 的 SHA-256 一致，旧版备份显示原先先 `.result()` 后 `submit` 的序列已被新次序替代。
- 原始日志为贡献者归档；本仓库未在 NPU 复跑。另有本地同构的纯 Python 控制流模拟（4 job、第 2 个抛 FileNotFoundError）得到 ok=3/failed=1，但不等同于 NPU 实测。
- 修复前后代码对照与日志结果成立，故 `verified`；没有性能收益声明。

## Limits

- 坏集仍是失败（failed=1，退出码非零）且不会自动重试；这里只证明异常不再级联，不保证所有 prepare/线程异常类型或并发边界。
- 只验证 4 集、FileNotFoundError 这一种输入异常与当前预取实现；不适用于其他模型引擎或无预取模式作为“已复现”。
- 没有测量预取吞吐收益，不能写成优化加速；无独立 NPU 复跑。
