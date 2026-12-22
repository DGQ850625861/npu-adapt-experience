---
type: Experience
kind: fix
id: flashocc/flashoccv2+custom.fisheye.r1/atlas-900-a3-ascend-910c/training/npu-side/hccl-allreduce-kdouble-ce-loss-cast-float32
title: HCCL allreduce kDouble：CE loss 被 class_weights 提升为 float64
summary: mmdet 的 class_balance float64 权重经 avg_factor 将 CE loss 提升为 float64，多卡 all_reduce 报 kDouble；应在仓库源码的 CE 返回处统一 cast 为 float32。
model: flashocc
version: flashoccv2+custom.fisheye.r1
target: atlas-900-a3-ascend-910c
stage: training
side: npu-side
category: dtype
status: verified
tags: [mmdet, ce-loss, hccl, float64, dtype]
stack_npu: Ascend 910C (A3, 16 die)
stack_os: unknown
stack_python: unknown
stack_cann: 8.0.RC3
stack_driver: unknown
stack_torch: "2.x"
stack_torch_npu: unknown
stack_framework: mmdet3d / mmcv
updated: 2026-12-22
---

## Context

- 单卡不崩；16 die torchrun 在首轮 loss 日志前崩溃：
  ```text
  RuntimeError: Unsupported data type { kDouble } for AllReduce
  ```
- 报错栈落在 `mmdet/models/detectors/base.py::_parse_losses` 的 `dist.all_reduce(loss.div_(world_size))`，看起来与业务代码相距较远。
- 两个常见误区：只把 cast 打在容器 `site-packages` 的 mmdet 中，重建容器后补丁丢失；看到 `cross_entropy` 内部已有 `weight.float()` 就以为安全，但 float64 也可经 `avg_factor`/除法从出口传染。

## Analysis

- `class_balance` 的 `cls_weights` 来自 NumPy 频率数组，转 tensor 后是 float64；`avg_factor` 用 `cls_weights[i]` 累加而成为 float64。
- `weight_reduce_loss` 的 `loss.sum() / avg_factor` 触发类型提升，使 `loss_occ`、`loss_seg`、`loss_cur_occ_img` 与总 loss 变为 float64；随后 HCCL all_reduce 不支持 `kDouble`。
- 已排除：CANN plog 膨胀（约 9 MB）、`/dev/shm` 不足（已设 `--shm-size 32g`，不足通常是 Bus error）、cgroup OOM（计数 0、无 OOM-killer 记录）。

## Change

- 在业务仓库的 CE loss 文件顶部加入 cast helper，并在 `cross_entropy`、`binary_cross_entropy`、`mask_cross_entropy` 三个 `return loss` 路径统一调用（各传不同 `name`）：
  ```python
  _NPU_FIX_F64_PRINTED = False

  def _loss_as_float32(loss, name):
      global _NPU_FIX_F64_PRINTED
      if loss.dtype == torch.float64:
          if not _NPU_FIX_F64_PRINTED:
              print(f"[NPU-FIX] loss '{name}' float64 -> float32 (first occurrence)")
              _NPU_FIX_F64_PRINTED = True
          loss = loss.float()
      return loss
  ```
- 补丁落在仓库源码并进入镜像/版本控制，避免仅修改运行容器的可写层；若还有上游权重、其他 loss 或除法的 float64 源，沿类型提升链一并处理，而不是只改日志数量。

## Verification

- 重跑训练后：`grep -ac 'NPU-FIX' work_dirs/<exp>/train.log` 等于 die 数（归档 16，每进程首次一次）；`grep -ac 'Unsupported data type' ...` 为 0。
- iter 50 loss `197.10`，对比 GPU/上一轮锚点 `197.50`，相对偏差约 `-0.2%`；修复未改变 loss 口径。
- 证据级别：原始贡献者修复前后训练日志的归档摘要；公开材料未附完整日志与权重。

## Limits

- 仅在 `stack` 所列 CANN/PyTorch/mmdet 环境验证；其他 CANN 版本对 kDouble 的支持、其他 loss 路径或自定义损失函数需重新确认。
- 该修复解决进入 HCCL 的 double 类型；不会修复 OOM、通信拓扑或数值精度实现差异。通用 all_reduce float64 经验见 `HCCL float64 all_reduce`（`hccl-float64-allreduce.md`）。
- 日志打印计数用于确认路径命中，不是精度证明；精度需在相同权重、数据与指标口径下另行对齐。
