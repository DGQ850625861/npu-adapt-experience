---
type: Experience
kind: optimization
id: flora/v1/atlas-900-a3-ascend-910c/inference/npu-side/gdn-forward-substitution-for-slow-triangular-solve
title: Flora Rewarder GDN prefill 的 solve_triangular 路径慢约 19×，改用显式前代
summary: Flora Rewarder 的 Qwen3.5 Gated DeltaNet 在昇腾上走 torch.linalg.solve_triangular 分支比同一函数的显式前代分支慢约 19×；纯 PyTorch 路径切到前代后 T=3995 单次 573.6→28.7 ms，Rewarder 300 集分数 299/300 一致，但并非逐位等价。
model: flora
version: v1
target: atlas-900-a3-ascend-910c
stage: inference
side: npu-side
category: operator
status: verified
tags: [gdn, solve-triangular, forward-substitution, prefill, rewarder]
stack_npu: Ascend 910_9392 (A3 / 910C; microbenchmark 1 die, Rewarder regression 4 die pipeline)
stack_os: Ubuntu 22.04 aarch64
stack_python: "3.11.14"
stack_cann: 8.5.0
stack_driver: 26.0.rc1
stack_torch: "2.11.0"
stack_torch_npu: "2.11.0"
stack_framework: Transformers 5.22.1 (Qwen3.5 modeling)
updated: 2026-12-22
---

## Context

- 场景：Flora Rewarder 的终局奖励推理（RoboRewardBench terminal 任务），模型为 Qwen3.5，含 48 层 Gated DeltaNet（GDN）；没有训练改动。
- 归档在一条 3995-token 真实样本上的参考路径 profiling：prefill 合计 28.72 s，其中 `gated delta rule` 的 48 次调用合计 **27.62 s（96.2%）**。需要先缩短这条 GDN prefill 路径。
- 上游 `torch_chunk_gated_delta_rule` 在昇腾栈上选择 `torch.linalg.solve_triangular(..., upper=False, unitriangular=True)` 时，T=3995 一次调用约 574 ms；同一函数已自带显式前代备选路径，不必先编写新的 NPU 算子。

## Analysis

- 固定版本的 Transformers/Qwen3.5 参考实现中，UT 变换后的三角系统有两条求解路径：默认路径调用 `torch.linalg.solve_triangular`；`is_torchdynamo_exporting()` 为真时走显式前代分支。两者解的是同一个三角系统，但浮点累加顺序不同，不能预先当作逐位相同。
- 在 Ascend 910_9392 上，对同形状、同输入的 `torch_chunk_gated_delta_rule` 做 A/B：默认三角求解分支约慢 **19–20×**。这是路径选择造成的差距，不代表昇腾算力不足，也没有定位到 CANN 内部的具体实现原因。
- 因此最小决策是**只选择已有的显式前代分支**，不改 GDN 数学公式、权重或解码逻辑。同一份归档还比较了 Triton/fla 近似内核；那是另一个决策与另一条证据，不能把它的数字算成本条的收益。
- 该路径的数值一致性用 `max|Δ| / max|reference|` 的相对误差和余弦相似度检查；业务回归还需确认 Rewarder 300 集分数没有系统性退化，不能只看单个算子的余弦相似度。

## Change

- 在 Rewarder 的 NPU 运行时增加 `--gdn-solve {auto,subst,triangular}` 选择器；纯 PyTorch 的优化档把固定版本模型模块的内部导出标记打开，使原函数走自带显式前代分支：
  ```python
  # rewarder/batch_utils/npu_runtime.py，strategy == "subst"
  import transformers.models.qwen3_5.modeling_qwen3_5 as modeling

  modeling.is_torchdynamo_exporting = lambda: True
  ```
- 复现 A/B 时须确保没有被 FLA 接管，并让两次运行只差求解分支（`triangular` 为基线、`subst` 为优化）：
  ```bash
  # 两个新进程均带 FLORA_NO_FLA=1；其余 jobs/model/format 等参数相同
  python -m batch_utils.terminal_reward_npu ... --gdn-solve triangular  # 基线
  python -m batch_utils.terminal_reward_npu ... --gdn-solve subst       # 优化
  ```
- 回退：改回 `--gdn-solve triangular`；不修改模型权重、Prompt、dtype 或注意力设置。当前 annotation 侧默认仍是 `ref`，不应因本条的 Rewarder 结果把它改成 `subst`。

## Verification

- 原始贡献者归档的 Triton 环境三路基准中，取纯 PyTorch 的原始 `__wrapped__` 函数，同进程、同输入张量只切换导出标记：`B=1, H=48, K=V=128`，BF16 `q/k/v`，seed 0，预热 1 次后同步计时，5 次取均值；FLA 不参与本表的两个数。

  | 序列长度 T | solve_triangular 分支 | 显式前代分支 | 加速 | 相对误差 | cos_min |
  |---:|---:|---:|---:|---:|---:|
  | 2822 | 415.0 ms | **21.9 ms** | **18.98×** | 0.00176 | 1.00000 |
  | 3995 | 573.6 ms | **28.7 ms** | **19.98×** | 0.00184 | 1.00000 |

  另一份更早的两路探针得到 414.1→22.0 ms（18.86×）和 575.9→29.0 ms（19.89×），与上表同向。
- 数值不是逐位相等：`cos_min` 只是四舍五入到 5 位小数显示 `1.00000`，相对 L∞ 误差约 `1.8×10⁻³`。不能写成“无损”或“bitwise 相同”。
- Rewarder terminal 全量集成回归：RoboRewardBench 300 集，原路径 A 为单 die、triangular；B 为 4 die pipeline、subst。两者 **score 相同 299/300**，唯一不同 1 条，输出文本不同 1 条；`|Δexpected_score|` 均值约 `0.0058`、最大 `0.0540`；MAE（1–5 分制）0.4367→0.4333、QWK 约 0.817→0.818。MAE/QWK 的微小变化不能用来声称“更准确”。
- 同轮 300 集运行中，B 路径记录 9 次重试错误（A 为 0）；之后对相关样本用原路径/前代路径共复跑 27 次均正常，未证实这些间歇错误由前代引入，但生产仍需保留重试与失败记录。
- 证据级别：原始贡献者的归档微基准、数值对比和 300 集集成回归；本仓库未独立复跑，也没有 GPU 同数据对照。

## Limits

- 只在所列 Ascend / CANN / PyTorch / torch_npu / Transformers 栈、`T=2822/3995`、`B=1,H=48,K=V=128` 的 BF16 GDN 形状上验证；其他模型、层数、长度、dtype、算子版本需重测。
- `is_torchdynamo_exporting` 是该固定版本模型模块供导出路径使用的内部标记，不是稳定公共 API；升级 Transformers 后必须确认分支仍存在且只影响目标调用，否则回退 `triangular`。
- 这是绕过慢路径，不是修好昇腾的 `solve_triangular` 内核；底座升级后若该分支变快，收益可能消失。归档未证明慢的具体实现原因，不能据此写 CANN 内部缺陷机制。
- 微基准的同拓扑 A/B 是本条性能证据；Rewarder 300 集对比同时从单 die 改成了 4 die pipeline，不能把 122.2→18.5 min 或任何总体倍数归给本条，也没有证明单条 6.6× 的端到端收益。
- 在另一环境的 annotation/Captioner 分层测试中，`subst` 对 24 条共同集只有 16/24 文本与参考相同，出现漂移（归档记录含语义级改写）；对 GT 的 caption token-F1 为 54.4 对 53.9，仅持平，默认保持 `ref`。因此本经验只适用于 **Rewarder terminal** 的已测路径，不可外推到 Captioner 文本等价、dense/rubric 或任意生成任务。
- 归档 Rewarder 结果没有 GPU 同数据产物；Rewarder 训练/微调、量化、批解码、推理服务上限均不在本条的验证范围。
