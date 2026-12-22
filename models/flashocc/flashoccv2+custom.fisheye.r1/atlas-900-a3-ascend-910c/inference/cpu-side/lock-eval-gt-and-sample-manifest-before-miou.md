---
type: Experience
kind: fix
id: flashocc/flashoccv2+custom.fisheye.r1/atlas-900-a3-ascend-910c/inference/cpu-side/lock-eval-gt-and-sample-manifest-before-miou
title: 推理 mIoU 掉点先锁 GT 与样本口径，不要先怀疑算子
summary: 同一权重因路径改写静默回退旧 GT 时，5 类 mIoU 可从 54.14 跌到 39.89；推理指标异常先锁权重、GT 版本、样本清单和指标口径。
model: flashocc
version: flashoccv2+custom.fisheye.r1
target: atlas-900-a3-ascend-910c
stage: inference
side: cpu-side
category: evaluation
status: verified
tags: [inference, miou, ground-truth, manifest, evaluation]
stack_npu: Ascend 910C (Atlas 900 A3 SuperPoD; 16 die single / 32 die dual)
stack_os: unknown
stack_python: "3.11"
stack_cann: 8.5.0
stack_driver: unknown
stack_torch: 2.6.0
stack_torch_npu: 2.6.0.post5
stack_framework: mx_driving 1.0.0
updated: 2026-12-22
---

## Context

- 推理/评估正常结束，无 Python 异常或 NPU 运行时报错，但同一权重下 5 类 mIoU 从 `54.14` 跌到 `39.89`。
- 某轮只有部分静态类明显偏低，`static_od` 基本不动；这种按类分化形态提示评测输入版本异常。
- 另有一轮 GPU 评 27,140 条、NPU 只评 554 条，5 类偏差 `5.64%`（其中 `static_od -31.51%`、`motion_obj +20.47%`）；覆盖不等价，不可用于模型精度结论。

## Analysis

- NPU 评估路径改写脚本只替换 pkl 根目录，没有断言 GT 版本后缀；旧 GT 目录仍然存在且可读，加载逻辑静默回退到旧版混合标注。
- 训练 loss 正常不能证明评测输入正确；同名 `mIoU` 也不能证明 GT、样本成员与统计口径一致。样本数/覆盖不等的指标变化同样不是算子或精度结论。
- 最终锁定同权重、同样本、同 GT 后，可比 5 类 mIoU 为 NPU `54.14`、GPU `54.50`（相对 `-0.66%`，绝对差 `0.36` 分）。

## Change

- 在数据加载或路径改写阶段 fail loud：统一断言 GT 后缀，并校验样本数量/成员；`<...>` 按你的数据 schema 替换：
  ```python
  GT_SUFFIX = "<EVAL_GT_SUFFIX>"
  EXPECTED_SAMPLE_COUNT = <EXPECTED_SAMPLE_COUNT>

  for item in data["infos"]:
      assert GT_SUFFIX in item["occ_path"], f"GT 后缀丢失: {item['occ_path']}"
      assert GT_SUFFIX in item["lidar_path"], f"lidar 后缀丢失: {item['lidar_path']}"

  assert len(data["infos"]) == EXPECTED_SAMPLE_COUNT
  ```
- 同时核对 checkpoint 来源/摘要或 iter 两侧一致；样本 ID 集合与过滤规则而不只总数；类别映射、混淆矩阵/mIoU 实现及分布式聚合 dtype（另见 `HCCL float64`（`../../training/npu-side/hccl-float64-allreduce.md`））；保留两侧评估日志、GT 清单与权重标识。
- 避免路径改写脚本只换前导目录而保留可静默回退的旁路，配置错误应直接失败。

## Verification

- 最终两侧样本清单均为 27,140 条且覆盖类别一致、GT 版本与权重固定；归档记录同一 5 类指标可复现。
- 最终对齐结果：5 类 mIoU GPU `54.50`、NPU `54.14`，相对偏差 `-0.66%`。
- `static obj` / `motion obj` 的样本数与统计口径不同，不纳入可比结论；归档只对 5 类 mIoU 给出结论，没有 NDS、RayPQ、FScore 或推理吞吐结论。
- 证据级别：原始贡献者归档中的多轮评估对照；公开材料未附完整日志与 27,140 条样本。

## Limits

- 这是特定模型、数据集和 GT 版本的案例；`54.14`/`39.89` 不是通用分数，GT 后缀断言只是防止静默回退的最小措施。
- 若权重、预处理/后处理或类别顺序不同，即使 GT 相同也不能直接比较；应先统一所有变量。
- 如果在同权重、同样本、同 GT 下仍出现大幅掉点，再转向推理链路、dtype 和算子；不能为了得到更高分数而更换评测集。
