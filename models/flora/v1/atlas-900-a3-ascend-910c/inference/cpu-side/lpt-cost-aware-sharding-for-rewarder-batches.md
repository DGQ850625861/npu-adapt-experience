---
type: Experience
kind: optimization
id: flora/v1/atlas-900-a3-ascend-910c/inference/cpu-side/lpt-cost-aware-sharding-for-rewarder-batches
title: Rewarder dense 20 条按历史任务成本做 LPT 分片，离线 makespan 317.4→250.1 s、实测 wall 247 s
summary: 让每条任务按上轮 job_s 作成本（个别缺失用已见最大 job_s 兜底；历史覆盖不足才退回视频字节数），降序贪心分给当前最轻副本；dense 20 条离线 makespan 317.4→250.1 s，随后同配置落盘 wall 247 s、20/20 成功。仅 dense 小批实测，rubric 的预测收益不算证据。
model: flora
version: v1
target: atlas-900-a3-ascend-910c
stage: inference
side: cpu-side
category: performance
status: reproduced
tags: [rewarder, sharding, lpt, makespan, data-parallel, scheduling]
stack_npu: Ascend 910_9392 (A3 / 910C; 4 replicas x 1 die)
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

- 场景：Rewarder 数据并行把任务分给每副本 1 die。轮转分片对时长参差的小批容易让一个长任务拖住最慢副本，其余副本提前空闲。
- 目标：在不知道本批真实耗时时，用历史 `job_s`（没有时用视频字节数代理）按成本降序分配到当前负载最小的副本，降低批次 makespan。
- 适用于奖励/评分的成本不均批次；不是 NPU 算子优化，也不保证大批量或成本均匀时有收益。

## Analysis

- 长短任务调度可用 LPT（Longest Processing Time first）：将成本降序贪心装入当前负载最低的分片。历史成本覆盖满足 `len(prev) >= max(1, N//2)` 时采用，个别缺失 id 用已见最大 `job_s` 兜底；覆盖不足时退回按视频字节数。
- 若所有成本估计都为 0，必须回退轮转并打印 WARN；否则会退化成全部分到同一副本。非法 JSON 行会直接报错，不是轮转回退分支。该健壮性分支是运行前提，不是 LPT 的收益。
- dense、terminal、rubric 的任务成本差异不同：dense 20 条的 makespan 可显著均衡，terminal 300 条本身较均匀，rubric 的 n=3 长输出预测不能冒充实测。

## Change

- `tools/rewarder_parallel.sh` 的成本感知分片：优先读 `FLORA_COST_FROM` 或同路径已有输出的 `job_s`，覆盖率不足一半则降级视频字节；按成本降序用贪心装到当前累计负载最低的 shard。
- 支持 `FLORA_COST_FROM`（历史/冒烟 JSONL 成本）、`FLORA_PARALLEL_RESUME` 与 `FLORA_DIES_PER_REPLICA`；副本启动参数和结果合并保持原口径。
- 回退顺序：`FLORA_COST_FROM` 为空时仍会尝试同路径已有 OUT 的 `job_s`；历史覆盖不足则用视频字节数；字节/成本全为 0 才回退轮转并 WARN。

## Verification

- dense 20 条同一批：轮转离线 makespan **317.4 s** → LPT **250.1 s（−21.2%）**。这是按每任务耗时核算的离线 makespan，不是实测总墙钟。
- 同配置实际运行 `dense_wall.log`：成本来自已知 `job_s`，分片 `[5,5,4,6]`，负载 `[249.2,250.1,226.5,248.7] s`（imbalance 2.6%）；合并 **20/20、errors 0**，含加载/合并的 `== wall: 247 s`。250.1 与 247 s 口径不同，不能直接相除。
- terminal 300 条 LPT 的收益约 +1.5%（2.5→2.5 min），基本持平；rubric 报告中的 −34.2% 是预测，验证 run 用了 n=1/512 的短输出，不是同配置实测，不能作本条收益。
- 证据为原始贡献者 `dense_wall.log`/成本分片日志与报告；无同轮轮转对照、无重复方差、无独立复跑，因此 `reproduced`。

## Limits

- 只对 dense 20 条有归档实测收益；不能外推到其他 N、成本分布或 rubric/terminal 长输出。
- 历史 `job_s` 来自相同输入/配置才有效；分布漂移或成本全缺时会退化到字节数/轮转。247 s 含加载/合并，不能当纯计算或与离线 250.1 s 混除。
- 不报告早前跨会话 354→292 s 为收益；rubric 预测量未验证。
- 正确性只核到 dense 20/20 成功、无错误；若需严格质量回归应另做输出/评分对比。
