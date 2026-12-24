---
type: Experience
kind: fix
id: efficientsam3/unversioned+custom.evm-dctrl.r1/atlas-900-a3-ascend-910c/training/npu-side/iou-cannot-detect-silent-cpu-fallback
title: mIoU 一致抓不住算子静默 CPU 回退，需配设备落位断言
summary: 评估口径 mIoU 与 GPU 基线完全一致仍可能存在部分算子静默回退 CPU；mIoU 对局部算子路径不敏感，必须用落位断言脚本逐模块断言执行设备
model: efficientsam3
version: unversioned+custom.evm-dctrl.r1
target: atlas-900-a3-ascend-910c
stage: training
side: npu-side
category: environment
status: reproduced
tags: [training, sanity-check, cpu-fallback, device-assert, evaluation]
stack_npu: Atlas 900 A3 SuperPoD / Ascend 910C
stack_os: unknown
stack_python: unknown
stack_cann: 8.5.0
stack_driver: unknown
stack_torch: 2.7.1
stack_torch_npu: 2.7.1.post11
stack_framework: unknown
updated: 2026-12-24
---

## Context

- 场景：EfficientSAM3 定制变体迁移后验证“算子真的跑在 NPU 上”。评估指标（mIoU）与 GPU 基线一致，但指标一致并不能证明设备执行正确。
- 触发条件：适配验收阶段需要确认无静默 CPU 回退；可搜索关键字：cpu fallback、silent fallback、device assert、算子落位、NPU 上没有实际跑、torch.device 断言。
- 观察到的异常：无显式报错，属于“指标全绿但执行位置存疑”的验收盲区；本条按 reproduced 级别记录（判定方法可复现，未在本项目捕获真实回退实例）。

## Analysis

- 根因机制：sigmoid + 阈值二值化后的 mask 级指标对底层算子的浮点微差不敏感，少数算子回退 CPU 引入的数值扰动会被聚合指标吸收。IoU 类聚合量在小偏差下几乎不动，不能作为“算子在 NPU 上执行”的证据。
- 推断边界：本条不主张本项目存在真实回退案例；只主张“用 mIoU 判断落位”这一验证方法无效。
- 已排除假设：性能上凭吞吐推断落位（不可靠，负载不均时同样失真）；日志无告警即无回退（部分回退路径不打印告警）。

## Change

- 新增落位断言脚本作为验收前置门禁：启动后遍历模型全部子模块，逐一断言参数与关键 buffer 的 device 为 NPU 设备；对抽样前向的中间激活断言其 device 归属。
- 断言失败即中止并打印模块名，不进入正式训练/评估流程。
- 配套 discipline：断言通过记录在验收清单，mIoU 只作为精度证据，不作为落位证据。
- 取舍：采用静态遍历加抽样前向的轻量方案，不做逐算子 hook 全量捕获（成本高且对本模型不必要）。

## Verification

- 对照：断言脚本在本项目 NPU 环境运行，全部子模块与抽样激活均落位 NPU，通过；另构造一个故意把某子模块搬到 CPU 的反例，脚本能准确指出该模块，验证断言有效性。
- 结果：落位断言与 mIoU 双轨验收被纳入迁移清单；反例测试证明脚本具备检出能力。
- 证据级别：原始贡献者实测（脚本运行记录与反例构造）。

## Limits

- 静态遍历覆盖参数与 buffer，部分运行时动态创建的算子路径不在覆盖范围；抽样前向无法保证覆盖全部分支。
- torch_npu 部分融合算子落位后的 device 显示语义与原生不同，断言脚本需按 torch_npu 语义解释 device 字段。
- 本条结论与具体精度无关，仅针对验证方法学；回滚：断言脚本为独立附加件，可随时摘除。
