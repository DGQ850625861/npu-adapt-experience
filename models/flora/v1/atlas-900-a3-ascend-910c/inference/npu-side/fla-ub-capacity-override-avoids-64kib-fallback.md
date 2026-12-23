---
type: Experience
kind: optimization
id: flora/v1/atlas-900-a3-ascend-910c/inference/npu-side/fla-ub-capacity-override-avoids-64kib-fallback
title: FLA 读不到 192 KiB UB 而回退 64 KiB，显式告知容量后单算子 20.4→12.2 ms
summary: Ascend 910 的 venv 中 FLA 因无法导入 tbe 把 UB 容量回退为 64 KiB；在导入 FLA 前设置 ASCEND_UB_CAPACITY_BITS=1572864，T=3995 的 GDN 单算子 20.4→12.2 ms，原始日志仅确认 absmax 相同。
model: flora
version: v1
target: atlas-900-a3-ascend-910c
stage: inference
side: npu-side
category: operator
status: reproduced
tags: [gdn, fla, triton, ascend, unified-buffer, tiling]
stack_npu: Ascend 910_9392 (A3 / 910C; 1 die)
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

- 场景：Flora Rewarder 的 Qwen3.5 Gated DeltaNet（GDN）prefill 在允许 FLA/Triton 接管后，仍有一条“硬件容量被低估”的调优线索。
- 在项目 venv 中，FLA 的 UB 管理器给出：

  `Using fallback UB capacity (65536 bytes): Cannot import tbe.common.platform.get_soc_spec`

- 目标：确认 FLA 使用的 unified buffer（UB）容量是否被环境探测错误降低，并让 Triton tile 使用 Ascend 910 的实际 192 KiB UB。

## Analysis

- FLA 在编译 Triton kernel 前读取 UB 容量；探测失败时静默回退到 64 KiB，tile 会比 192 KiB 硬件允许的更保守。
- 这是依赖探测问题，不是 GDN 数学变化。探针脚本与运行时代码把 Ascend 910 的容量写为 192 KiB，即 196608 bytes，对应 FLA 环境变量 `ASCEND_UB_CAPACITY_BITS=1572864`（bits）。
- 变量必须在导入/编译 FLA 前生效。探针另测了 `source` CANN 的 `set_env.sh` 让 `tbe` 可导入的路径；它与显式变量得到相同的 12.2 ms，支持“补上正确容量信息即可”的判断。
- 原始探针日志的三个 `ub_capacity_bits` 都是 `None`，所以 192 KiB 不是该日志读出的硬件读数；它来自探针脚本/运行时的 Ascend 910 假设，仍应在其他 SoC 上验证。

## Change

- 在 `rewarder/batch_utils/npu_runtime.py` 的激活逻辑里，当 FLA 已启用且用户未指定容量时，于 FLA 导入前设置：

```python
DEFAULT_UB_CAPACITY_BITS = "1572864"  # 192 KiB, in bits

if fla_active and not os.environ.get("ASCEND_UB_CAPACITY_BITS"):
    os.environ["ASCEND_UB_CAPACITY_BITS"] = (
        os.environ.get("FLORA_UB_CAPACITY_BITS")
        or DEFAULT_UB_CAPACITY_BITS
    )
```

- 可用 `FLORA_UB_CAPACITY_BITS` 覆盖；没有 FLA 时不要设置。等价的手工规避是先 `source /usr/local/Ascend/ascend-toolkit/set_env.sh`，让 `tbe` 可导入，再启动同一 venv。
- 只在确认该硬件/运行时确有 192 KiB UB 时使用默认值；更小 UB 的芯片可能直接在 Triton 编译期以 `ub overflow` 失败。

## Verification

- 原始微基准：同一 T=3995、B=1、H=48、K=V=128、BF16 q/k/v、seed 0；三个条件各起独立进程，先调用一次编译，再同步计时 5 次取均值。仅单算子，不是端到端。

| 条件 | 单次 GDN | 输出 `absmax` |
|---|---:|---:|
| A：不设变量，FLA 回退 64 KiB | 20.4 ms | 0.008667 |
| B：导入前设 `ASCEND_UB_CAPACITY_BITS=1572864` | 12.2 ms | 0.008667 |
| C：`source` CANN `set_env.sh`、不显式设变量 | 12.2 ms | 0.008667 |

- 按原始值，B/C 相对 A 约 **1.67×**，单算子延迟减少约 40%。B 与 C 相互复现，说明收益不是只靠一个环境变量名称。
- **正确性证据只到该样本的 `absmax` 相同**：探针只打印输出最大绝对值，没有保存跨条件张量比较、allclose 或哈希；不能写成逐位一致，因此本条保持 `reproduced`，不升为 `verified`。
- 证据为原始贡献者归档的一次微基准及 B/C 复现，不是本仓库独立复跑。

## Limits

- 只验证了一个长度、一个 shape、一个 Ascend 910_9392；未验证端到端墙钟、其他长度、batch、SoC、CANN 或 FLA 版本。
- 原始探针未做全张量等价检查；使用前应在目标硬件上补 `torch.allclose`/逐元素误差与实际任务回归。
- 不要把默认 192 KiB 硬编码到容量更小的芯片；保留环境变量回退并观察编译失败。
- FLA 与 F01 的纯 PyTorch 显式前代是两个独立决策；本条的性能数字只说明容量覆盖的增量。
