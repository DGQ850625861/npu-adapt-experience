---
type: Experience
kind: fix
id: flashocc/flashoccv2+custom.fisheye.r1/atlas-900-a3-ascend-910c/training/npu-side/bev-pool-v2-cuda-so-load-fail-ops-wrapper
title: bev_pool_v2 CUDA 扩展加载失败：ops 层 wrapper 路由到 mx_driving v2/v3
summary: NPU 容器不能加载旧 CUDA 扩展时，可在 ops 层保留原 8 参签名并路由到 mx_driving.bev_pool_v2/v3，模型零改动；v3 自带 autograd，必须直调。
model: flashocc
version: flashoccv2+custom.fisheye.r1
target: atlas-900-a3-ascend-910c
stage: training
side: npu-side
category: operator
status: verified
tags: [bev-pool, mx-driving, wrapper, autograd, aarch64]
stack_npu: Ascend 910C (single card)
stack_os: aarch64 container (distro unknown)
stack_python: "3.11"
stack_cann: 8.5.0
stack_driver: unknown
stack_torch: "2.6"
stack_torch_npu: 2.6.0.post5
stack_framework: mx_driving 1.0.0
updated: 2026-12-22
---

## Context

- NPU 容器中 `import bev_pool_v2_ext` 抛 `OSError`，训练启动即失败，且异常绕过原有的 `try/except ImportError` 兜底。
- 容器为 `aarch64` + Python 3.11；待加载扩展是按旧环境编译的 `cpython-38` `.so`。
- 调用链：`view_transformer.voxel_pooling_v2 → voxel_pooling_prepare_v2 → bev_pool_v2_ext`。模型已有 `mx_driving` 可替代算子。

## Analysis

- 原自研扩展的指令集/CPython ABI 与 NPU 容器不匹配；动态加载失败抛的是 `OSError`，不是 `ImportError`，所以原兜底没有捕获。
- 原版 `bev_pool_v2` 是 8 参接口，依赖上游 `voxel_pooling_prepare_v2` 做 argsort/interval 统计。`mx_driving.bev_pool_v2` 兼容 8 参并消费 interval；`mx_driving.bev_pool_v3` 是 6 参、不需要 interval、内部自带反向且官方推荐。
- 因此模型是否必须删除 interval 计算，取决于 ops wrapper 暴露的签名，不是选 v2/v3 的必然要求；若 wrapper 保留 8 参，模型层可不改。

## Change

- 方案 A（归档首选，模型零改动）：在 `bev_pool.py` 保留 8 参 wrapper；GPU 可加载原扩展时走原版，否则 NPU 根据环境变量选 v2 或 v3。
  ```python
  import os
  ext = None
  try:
      import bev_pool_v2_ext as ext
  except Exception:
      pass
  if ext is None:
      import mx_driving

  def bev_pool_v2(depth, feat, ranks_depth, ranks_feat, ranks_bev,
                  bev_feat_shape, interval_starts, interval_lengths):
      if ext is not None:
          return ext.bev_pool_v2(depth, feat, ranks_depth, ranks_feat,
                                 ranks_bev, interval_starts, interval_lengths)
      if os.environ.get("MX_BEV_POOL_VERSION", "2") == "2":
          return mx_driving.bev_pool_v2(
              depth, feat, ranks_depth, ranks_feat, ranks_bev,
              bev_feat_shape, interval_starts, interval_lengths)
      return mx_driving.bev_pool_v3(
          depth, feat, ranks_depth, ranks_feat, ranks_bev, bev_feat_shape)
  ```
  实跑用 `MX_BEV_POOL_VERSION=3`；代价是 v3 路径仍会计算并被忽略 argsort/interval。
- 方案 B（性能优先）：wrapper 直连 v3 的 6 参签名，模型层同步删除无效 interval 计算，并将 autocast 导入改为 `torch_npu.npu.amp.autocast_mode`、`register_module` 去掉 `force=True`；会与 GPU 版产生多处 diff。
- **v3 不能再包进 `autograd.Function`**：forward 的 no-grad 上下文会屏蔽 v3 自带的计算图，反向时报 `ValueError: not enough values to unpack`。NPU 路径应直接调用 `mx_driving.bev_pool_v3`；避免把已自带 autograd 的算子再包一层。
- 配套环境：卸载容器中混入的 x86-64 第三方 CUDA 扩展包，让 import 进入正确降级；显式 `--gpu-id 0`；原 AdamW 若因 OptimizerHooks 缺融合接口，使用 `--cfg-options optimizer.type=NpuFusedAdamW`；只读代码仓时将 `--work-dir` 指向可写目录。

## Verification

- wrapper 随机张量测试：按原版 8 参调用，v2/v3 两条路径前向与反向梯度均通过。
- 归档单卡实测：原版参考实现代码只读、零改动，仅命令行覆盖 `max_iters`、优化器类型与工作目录，连续 100 iter 无报错；iter 50 loss `201.686`、grad_norm `287.58`、显存约 `29 GB`；iter 100 loss `142.990`（较 iter 50 下降约 29.2%）、grad_norm `358.03`。
- 证据级别：原始贡献者的单卡实测与 wrapper 单测记录；公开材料未附原始张量输出、训练日志或权重，不能把 100 iter 收敛当作与 GPU 长时间训练精度完全等价。

## Limits

- 仅在 `stack` 所列环境验证；不同 Python ABI、mx_driving 版本、算子签名或 CANN 版本需重新确认。
- v2/v3 的计算实现不同；归档记录两方案数值等价，但公开证据不足以外推到任意输入或训练规模。方案 A 可运行不代表 v3 路径的无效预计算已消除。
- 自研扩展加载失败也可能有其他根因（缺系统库、权限、错误架构）；本经验只针对已确认的 ABI 不匹配与算子接口替换。
