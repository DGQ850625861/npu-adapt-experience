---
type: Experience
kind: fix
id: efficientsam3/unversioned+custom.evm-dctrl.r1/atlas-900-a3-ascend-910c/training/npu-side/step-trace-free-ratio-decides-host-bound
title: 端到端耗时差距易误读为算力差距，需先以 step_trace 下发间隙占比定位瓶颈
summary: 训练 33min 对 GPU 26min 的差距中，单步 0.35s 里 NPU 忙时仅 142ms（约 40%），瓶颈在 host 下发而非 kernel 算力；只看端到端耗时或算子耗时排行会选错优化对象
model: efficientsam3
version: unversioned+custom.evm-dctrl.r1
target: atlas-900-a3-ascend-910c
stage: training
side: npu-side
category: performance
status: verified
tags: [training, profiling, host-bound, step-trace, bottleneck, performance]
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

- 场景：迁移交付完成后启动性能优化前。开箱基线：20 epoch 训练 33min 对 GPU 基线 26min（1.11 倍），稳态单步 0.32 至 0.37s（两轮独立运行互证）。
- 触发条件：制定优化方案需要判定瓶颈归属；可搜索关键字：step_trace、Free、Stage、Computing、host-bound、下发、瓶颈定位、torch_npu profiler。
- 观察到的异常：只看端到端耗时与算子耗时排行会得出“算子慢、算力不足”的结论；实际单步内 NPU 空闲（Free/Stage）占 72% 至 80%，算子本身不是主要矛盾。

## Analysis

- step_trace_time.csv 三个稳定 step：NPU 计算忙时 142.4/142.1/142.7ms，Free/Stage 占比 70.8%/72.3%/79.6%；步内最大 host 间隙挂在小算子下发等待上（aclnnInplaceCopy_Cast 8.9ms、Matmul_Transpose 6.9ms、Reciprocal 5.3ms），是典型逐算子下发的 host-bound 形态。
- 数据供给已排除：DataLoader Data Time 约 0.01s/step。通信已排除：单卡 DDP 集合通信 0.06 至 0.12ms（占比 0.03%）。
- 算子构成佐证：MatMul 族仅占忙时 24.5%，格式转换（TransData/Transpose/Cast/MemSet）占 28.0%——大量小算子与格式转换正是 host-bound 的伴生特征，而非算力不足。
- 已排除假设：显存不足（峰值 5.00GB/11GB）；数值异常（收敛在验收线内）。

## Change

- 判定流程固化：优化决策前必读 step_trace_time.csv 的 Computing/Communication/Free/Stage 四列占比；Free/Stage 显著（大于 30%）先治下发链路（图模式、算子融合、减少小算子），Computing 占比高才进入 kernel 级优化。
- 基于该判定产出优化路线（按收益/成本排序）：① 图模式/算子融合，预估单步 0.35s 降至 0.15 至 0.18s（约 2 倍，NPU 忙时 142ms 为物理下限）；② 格式转换削减（占忙时 28%，预估收益 5% 至 8%）；③ roi_align 等 CPU 回退算子消除；④ DataLoader 调参收益约为零，不投入。

## Verification

- 三个 step 的 step_trace 数值一致指向 host-bound，与两轮独立训练运行的稳态耗时互证；profiler 产物（kernel_details/op_statistic/step_trace CSV）可复跑核对。
- 证据级别：原始贡献者实测（profiler 产物级证据）。优化实施后的同口径前后对比属后续工作，本条仅覆盖瓶颈判定环节。

## Limits

- 判定经验基于单卡小模型场景；多卡下通信与计算的重叠会改变 Free/Stage 的解读，需结合通信列一起看。
- “约 2 倍”为画像推算值而非实测提升；优化实施后必须按同口径复测并修正结论，引用时应标注“预估”。
- 关联经验：`roi-align-silent-cpu-fallback-in-mask-head.md`（回退算子登记）与本条判定流程配合使用。
