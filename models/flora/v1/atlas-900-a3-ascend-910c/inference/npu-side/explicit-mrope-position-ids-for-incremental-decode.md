---
type: Experience
kind: fix
id: flora/v1/atlas-900-a3-ascend-910c/inference/npu-side/explicit-mrope-position-ids-for-incremental-decode
title: Qwen3.5 增量解码显式传 M-RoPE position_ids，避免缓存长度与单 token 错位
summary: 手写单 token greedy 循环在非空 KV cache 上调用 Qwen3.5 时，默认 position_ids 由整段 attention mask 生成，与长度 1 的输入不匹配；CPU 极小模型复现了形状错误，同 cache/输入下显式传三路 M-RoPE cache 长度加 rope_delta 即成功，原 NPU traceback 仍缺。
model: flora
version: v1
target: atlas-900-a3-ascend-910c
stage: inference
side: npu-side
category: operator
status: reproduced
tags: [qwen3.5, m-rope, position-ids, kv-cache, incremental-decode]
stack_npu: Ascend 910_9392 (A3 / 910C; 4 die pipeline for 300-episode regression)
stack_os: Ubuntu 22.04 aarch64
stack_python: "3.11.14"
stack_cann: 8.5.0
stack_driver: 26.0.rc1
stack_torch: "2.11.0"
stack_torch_npu: "2.11.0"
stack_framework: Transformers 5.22.1 (Qwen3.5 modeling)
updated: 2026-12-24
---

## Context

- 场景：Flora Rewarder 的 Transformers 5.22.1 自建增量 greedy 解码循环。模型是带三路 M-RoPE 的 Qwen3.5，逐 token 调用时传入完整 attention mask，KV cache 在首步之后非空。
- 原始适配记录转抄到两类设备报错：

  `aclnnCat failed, error code is 161002`

  `AclNN_Parameter_Error(EZ1001): dim 2 of tensor 1 is [1], should be equal to tensor 0 [2823]`

- 目标：让增量步的 RoPE 位置张量形状与当前 token 匹配，避免把前缀长度当成新输入的 token 维。

## Analysis

- 模型源码在 `past_key_values_length > 0` 且传入 attention mask 时，用整段 mask 的累计和生成 `position_ids`；该长度是历史加当前的前缀长度，而手写循环的 `input_ids` 只有当前一个 token。
- RoPE 对位置编码做拼接时，一边的序列维为 1，另一边为前缀长度（转抄例子是 2823），因此形状不匹配。直接症状来自 RoPE 位置构造，而不是数值精度或权重。
- 修复方向是绕过模型对旧缓存的默认推导：读取模型的 `rope_deltas`，把当前 token 的绝对位置显式写成 `cache.get_seq_length() + rope_delta`。三路 M-RoPE 必须一起传，形状为 `(3, n, 1)`，不能只给一维位置。
- **证据限制**：原始工程中只找到适配报告转抄的两行报错，没有原始 NPU traceback 日志；2026-12-24 已补 CPU 极小模型同输入修前/修后复现（见 Verification），但它是不同 transformers 版本的 CPU 形状错误，不能当作原始 NPU 日志。

## Change

- 在 `rewarder/batch_utils/npu_engine.py` 的增量循环中，模型前向调用显式传入与当前 token 对齐的 M-RoPE 位置；单 token 与批量路径分别按 `(3, 1, 1)`、`(3, n, 1)` 构造，并由 `_decode_position(model, cache)` 从 `model.model.rope_deltas` 取偏移：

```python
def _decode_position(model, cache) -> int:
    rd = getattr(model.model, "rope_deltas", None)
    delta = int(rd.flatten()[0].item()) if rd is not None else 0
    return int(cache.get_seq_length()) + delta

# 单 token 增量步；批量 n token 把第二维改为 n
position_ids = torch.full(
    (3, 1, 1),
    _decode_position(model, cache),
    dtype=torch.long,
    device=cur_ids.device,
)
```

- 批量 n 个新 token 使用 `(3, n, 1)`；不要把前缀长度留在当前 token 的序列维。
- 该修复只属于自建解码循环的 `position_ids` 接口约定，不是对上游模型数学或所有权重路径的改写。

## Verification

- **CPU 最小修前/修后对照（2026-12-24 新补）**：在 `torch 2.15.0+cpu`、`transformers 5.24.1` 中用随机初始化的极小 `Qwen3_5TextModel`（21,516 参数），prefix 17 token 后 cache 长度 17，再喂同一 1 token、attention_mask 长度 18。调用实际的 `Qwen3_5Model.compute_3d_position_ids` 未显式给位置时返回 **`(3,1,18)`**；模型前向报 `RuntimeError: Sizes of tensors must match except in dimension 3. Expected size 18 but got size 1 for tensor number 1 in the list.` 同一 cache/输入改为显式 `position_ids=torch.full((3,1,1),17)` 后前向成功：last_hidden_state `(1,1,32)`、cache 长度 18、数值全 finite。复现脚本与原始 stdout 放在适配工程 `tools/tests/test_mrope_cpu_repro.py`、`last_mrope_cpu_repro.log`（不进经验仓库）。这是**CPU 极小模型的机制复现**，不是原 NPU 栈复跑。
- 300 集 RoboRewardBench terminal 最终在 4 die 连续层块流水线上完成：`rewarder_eval_repo.json` 为 n=300、无缺失预测，MAE **0.433333**、QWK **0.817769**、exact **0.69**。最终输出记录中有 5 次中途错误经重试补齐，并非零异常。
- 与脚本版 300 集输出对比：整数 score **300/300** 相同；但 expected_score 297/300 相同、probabilities 295/300 相同，`max|Δexpected|=0.0725`，所以不能写“逐位一致”或“概率全同”。
- 该 300 集对比同时包含抽取共用引擎等重构，而且修复前后没有同失败条件的 A/B；它证明重构后的循环能完成全量评分，不足以单独证明是这一处 `position_ids` 修复消除了原始 `aclnnCat`。
- 证据为原始贡献者的集成输出与源码 + 上述 CPU 极小模型对照；原始 NPU 报错栈未归档，因此标 `reproduced`，不标 `verified`。

## Limits

- 仍未留存原始 NPU 报错日志/完整堆栈；CPU 复现使用 transformers 5.24.1（原工程为 5.22.1）、极小随机模型与 17-token 前缀，不是原 27B 权重、原 NPU 算子/报错栈的复跑；原 300 集全量也没有同失败条件的单变量 A/B。该对照只证实位置构造这一处机制。
- 仅针对 Transformers 5.22.1 的 Qwen3.5 三路 M-RoPE 与自建 greedy 循环；不保证其他缓存实现、其他模型或框架版本。
- 300/300 只是整数分一致，连续 expected/probabilities 存在差异；不能外推到 FLA 的近似误差、其他解码模式或训练。
