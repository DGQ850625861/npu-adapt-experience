---
type: Experience
kind: optimization
id: flora/v1/atlas-900-a3-ascend-910c/inference/cpu-side/rewarder-parallelism-pipeline-capacity-data-parallel-throughput
title: Rewarder 多 die 并行选择：整模型放得下时用数据并行提吞吐，PP2×2 仅作 4 相机 rubric 的容量探针
summary: terminal 与 dense 的每卡可容纳完整副本，4 副本×1 die 数据并行实测 159/247 s 完成全量；4 相机 rubric 的 PP2×2 只有单集、0 个有效解析样本的 job_s 探针，不能当作已验证吞吐或正确性。
model: flora
version: v1
target: atlas-900-a3-ascend-910c
stage: inference
side: cpu-side
category: performance
status: reproduced
tags: [rewarder, multi-die, data-parallel, pipeline-parallel, throughput, capacity]
stack_npu: Ascend 910_9392 (A3 / 910C; terminal/dense 4 replicas x 1 die; rubric PP probe 2 or 4 dies)
stack_os: Ubuntu 22.04 aarch64
stack_python: "3.11.14"
stack_cann: 8.5.0
stack_driver: 26.0.rc1
stack_torch: "2.11.0"
stack_torch_npu: "2.11.0"
stack_framework: Transformers 5.22.1; FLA/triton-ascend with triton 3.6.0
updated: 2026-12-22
---

## Context

- 场景：在 4 个逻辑 die 上部署 Flora Rewarder。terminal 单 die 可容纳完整 bf16 模型；dense 同样可以；rubric 的 4 相机长 prompt（探针为 15594 token）则需要更长思考输出，容量与时延取舍不同。
- 目标：区分“让一个放不下的模型跨 die 运行”的流水线并行（PP）与“每 die 一份完整模型、分片处理作业”的数据并行（DP），避免把容量扩展误报为单请求提速。
- 本机驱动由 `rewarder_parallel.sh` 把总 die 数和每副本 die 数解耦；问题不是新增算子，而是怎样分配相同硬件给副本。

## Analysis

- 数据并行：每个副本占 `DIES_PER_REPLICA=1`，复制完整权重并各自领作业；硬件数增加的是并发作业吞吐，单个请求的层间路径不变。terminal/dense 的每卡 HBM 足够时，这是更直接的吞吐办法。
- 流水线并行：一个副本跨多个 die，按连续层块切权重，单 token 顺序经过各段并发生层间搬运；它降低每 die 权重占用，但不会自动降低单流延迟。4 相机 rubric 的完整模型在单 die 上是否适合、PP2×2 是否划算，需要容量与端到端评分验证。
- 原始 PP 对照只有一个 4 相机 episode、`max-new-tokens=512`，三路都 `parsed_samples=0`、`scores=null`：它连有效评分都没产生，不能用来证明正确性或吞吐。
- `ab_3way_report.log` 的 A/B/C 是三路 GDN 内核/前代对照（B/C 都带 4 die 流水线），不是 PP 与 DP 的对照；其 `total` 是各集 `job_s` 求和，不是含加载/启动的墙钟。

## Change

- 驱动参数改为“总 die 数 + 每副本 die 数”：`FLORA_DIES_PER_REPLICA` 默认 1，副本数 `N = TOTAL_DIES / DIES_PER_REPLICA`；每个副本独立进程并传 `--devices DIES_PER_REPLICA`。
- `DIES_PER_REPLICA=1` 自动用 `--sync-every 0`，`≥2` 自动用 `--sync-every 1`（显式传入优先）；用 LPT 代理耗时给各副本分片，合并各分片后再打印整体 wall。
- 推荐策略：terminal/dense 每 die 放得下时用 **4 副本×1 die 数据并行**；4 相机 rubric 才保留 PP2×2 候选，必须先补有效评分和端到端测量，不能直接当已验证优化上线。

## Verification

- **terminal 数据并行实测**：4 replicas×1 die、量化+score-prefix、LPT 4 分片；`terminal300_wall.log` 记录合并 300/300、errors 0、每集 job_s 均 1.5 s，**`== wall: 159 s`**（含模型加载与合并）。`terminal300_wall_out.jsonl` 与 `quant300_out.jsonl` 重算 score/expected_score/probabilities **300/300 相同**。
- **dense 数据并行实测**：4 replicas×1 die、bf16、20 集；`dense_wall.log` 记录 20/20、errors 0、job_s 均 40.0 s、**`== wall: 247 s`**。输出与上一轮 4 副本×1 die 的 `dense_20_episodes.jsonl` 重算 worst_score/mean_score **20/20 相同**。
- **rubric PP 探针（仅 job_s）**：同一 15594-token ALOHA episode、bf16、FLA、512 token、n=1、temperature/top_p 1.0：PP4×1 job_s **123.1 s**；PP2×1 **101.6 s**；PP2×2 两副本分别 **102.9 s、104.2 s**。三组输出全部没有解析出任何样本，既无分数也无 GT；且 job_s 不含加载、启动或合并，不能写成整轮吞吐实测。
- 证据为原始贡献者的 wall 日志、输出 JSONL 与 `job_s` 探针；无独立复跑，无完整并发曲线。

## Limits

- terminal/dense 的 4×1 die 墙钟证明该部署形态能完成全量并保持结果一致；未与同轮单副本做隔离 A/B，所以不报精确并行倍率。报告中的 211 s 与 3.6× 是推算，不引用为实测。
- 4 相机 rubric 的 PP2×2 只在一条 episode、未解析出答案的探针里比较了 `job_s`；没有评分正确性、没有总墙钟，不能宣称“PP 不提速”为普遍定律，也不能推荐上线。
- 不能把 PP2×2 外推到单 die 放得下的 terminal/dense；也不能把 `ab_3way_report` 当 PP vs DP。
- 只验证该 Ascend 910C 软件栈与这几种 workload；模型更长上下文、更多副本、批内调度或 CPU/I/O 瓶颈改变时需重测。
