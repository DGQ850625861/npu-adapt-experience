---
type: Experience
kind: fix
id: efficientsam3/unversioned+custom.evm-dctrl.r1/atlas-900-a3-ascend-910c/training/npu-side/ddp-nddp-sink-conflicts-with-profiler-record
title: DDP find_unused_parameters 的 _DDPSink 与 torch_npu profiler RECORD 态冲突，单卡采集需解包 module
summary: profiler 进入 RECORD 态后 _DDPSink 钩子抛 Can not create ListType with None type 使训练崩溃；world_size=1 场景解包 trainer.model.module 后采集正常且不损失画像代表性
model: efficientsam3
version: unversioned+custom.evm-dctrl.r1
target: atlas-900-a3-ascend-910c
stage: training
side: npu-side
category: environment
status: verified
tags: [training, profiler, ddp, find-unused-parameters, torch-npu, profiling]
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

- 场景：EfficientSAM3 定制变体训练性能画像，torch_npu.profiler（CPU+NPU activity）挂到正式训练配置（单卡、find_unused_parameters=true）上采集。
- 触发条件：profiler step 进入 RECORD 态并触发首次反向传播时崩溃；可搜索关键字：_DDPSink、Can not create ListType with None type、torch_npu profiler、find_unused_parameters、RECORD。
- 观察到的异常：`[rank0] Can not create ListType with None type`，栈指向 DDP sink；同一配置不挂 profiler 可正常训练。

## Analysis

- 根因：find_unused_parameters=true 使 DDP 在反向图中插入 _DDPSink；profiler RECORD 态重建算子元信息时与该 sink 的 ListType 构造冲突（torch 2.7.1 + torch_npu 2.7.1.post11 组合实测复现）。
- 关键事实：world_size=1 时 DDP 本身空转（无对端 allreduce），解包 module 不改变计算路径；单步耗时与正式训练日志口径一致可证。
- 已排除假设：profiler 配置问题（降低采集 level、关闭 stack 仍复现）；数据相关（崩溃点固定在首个反向传播）。

## Change

- 单卡采集：挂 profiler 前解包模型——若 `trainer.model` 存在 `module` 属性则替换为 `trainer.model.module`，训练脚本本体不动。
- 多卡不适用此规避（解包会丢失 allreduce 语义）；替代思路（未验证）：采集窗口内临时关闭 find_unused_parameters（需先确认冻结结构下无未使用参数），或仅采集单个 rank。
- 采集脚本同时设置 max_epochs=1 并在启动日志打印解包标记，保证采集运行与正式运行的差异可追溯。

## Verification

- 解包后 181 步采集成功，trace 全套产物（kernel_details/op_statistic/step_trace CSV）落盘；稳态单步 0.35s 与正式训练日志口径一致，画像代表性成立。
- 证据级别：原始贡献者实测（报错复现 + 修复后完整采集）。

## Limits

- 仅在单卡 + find_unused_parameters=true + torch 2.7.1/torch_npu 2.7.1.post11 组合验证；多卡与其他 CANN/torch_npu 版本未验证。
- 解包仅限采集场景，不能作为训练形态的长期改动（会绕过 DDP 语义）；多卡场景的可行采集方案待验证。
