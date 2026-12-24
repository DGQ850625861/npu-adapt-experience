---
type: Experience
kind: fix
id: flora/v1/atlas-900-a3-ascend-910c/inference/cpu-side/mfu-denominator-dense-gemm-peak
title: MFU 分母误用 prefill 形状峰值 337 TFLOPS，改实测稠密 GEMM 319.3 后 terminal 为 26.6%；工具与报告已同步，逐次基准仍缺
summary: 旧报告把 prefill M=4096 的单个 in_proj_qkv 算子测值 337 TFLOPS 当作本卡 GEMM 峰值；实测 bf16 稠密 GEMM 8192³=295.4、16384³=319.3，采用最高中位 319.3 作代理分母，terminal MFU 由 25.2% 改为 26.6%。2026-12-24 已同步三份采集器默认值、全部派生的 terminal/rubric 指标 JSON 及当前报告，交付机检的 MFU 两项 PASS；原始逐次基准日志、迭代次数与 wall 1 s 差异仍未补齐，列作限制。
model: flora
version: v1
target: atlas-900-a3-ascend-910c
stage: inference
side: cpu-side
category: performance
status: reproduced
tags: [mfu, performance, gemm, denominator, benchmark, metrics]
stack_npu: Ascend 910_9392 (A3 / 910C; 1 die GEMM peak, 4 replicas terminal)
stack_os: Ubuntu 22.04 aarch64
stack_python: "3.11.14"
stack_cann: 8.5.0
stack_driver: 26.0.rc1
stack_torch: "2.11.0"
stack_torch_npu: "2.11.0"
stack_framework: Transformers 5.22.1
updated: 2026-12-24
---

## Context

- 场景：Flora 适配报告用 MFU 表示 Rewarder terminal 相对硬件上限的比例。MFU 的分子是估算模型 FLOPs、分母是“峰值算力 × 时间”，峰值来源必须与 dtype/形状口径一致。
- 旧 `CHANGES §30` 称“本卡实测峰值 337 TFLOPS（8192³ GEMM）”；但同文件另一处记录 8192³ 稠密 GEMM 约 300，337 实际来自 prefill M=4096 的单个 `in_proj_qkv` 算子。问题在分母的来源/适用范围被误标，不是 337 从未测到。
- 目标：找一个可复核的 bf16 稠密 GEMM 代理峰值并重算 MFU，避免把算子形状峰值当硬件峰值。

## Analysis

- 原始摘要 `peak.json`（单 die、bf16）给出三个稠密 GEMM 形状的中位：8192³ **295.4 TFLOPS**（p10 290.4 / max 302.8），4096³ 302.3，16384³ **319.3**（p10 318.6 / max 319.7）。常规 warmup/计时说明来自补采记录文字；该 JSON 不含 warmup 字段，且 16384³ 的 `iters=10` 与文字称计时30次不一致。主报采用三个形状中的最高中位数 319.3，不是单次最大值 319.7。
- terminal 的模型 FLOPs 估算：`N≈27.36B`（由约 50.97 GiB bf16 权重反推），prompt 合计 979203 token、decode 300 token；`FLOPs=2×27.36e9×(979203+300)=5.35984e16`。按 `wall_s=158 s` 得聚合 339.23 TFLOPS、每 die 84.81 TFLOPS。
- 所以旧 337 分母给 **25.2%**；换成 319.3 给 **26.6%**（若并列 8192³ 的 295.4 口径则 **28.7%**）。分子/墙钟完全没变，不能写“优化后吞吐提升”。

## Change

- **报告整改（上一轮）**：最终报告 §1.6、§4.6.2 与后续标注线指标把 MFU 分母从 337 改为实测稠密 GEMM 最高中位 **319.3 TFLOPS**，terminal/rubric 主报改为 26.6% / 1.5%，并把 8192³ 口径的 28.7% 作为附表。
- **工具链与产物整改（2026-12-24 完成）**：三份同内容 `collect_metrics.py`（适配工具、性能报告工具、rewarder evidence 工具）的默认 `--peak-tflops` 从 337.0 改为 **319.3**，示例同步；帮助文字从“8192³ GEMM”改为“最高实测 bf16 稠密 GEMM 中位 16384³=319.3；8192³=295.4”，并注明不是 prefill 单算子峰值。
- 全部派生的 `metrics_terminal.json` 改为 `peak_tflops_ref=319.3`、`mfu_per_die_vs_measured_peak=0.266`；历史 `_metrics2` 是另一种 schema，原把聚合 TFLOPS/单 die 峰值错算为 0.988，现按 `(332.9/4)/319.3` 重算为 0.261。全部派生的 `metrics_rubric.json` 改为 `319.3` 与 `0.015`。这些是修正派生值，不修改原始 `peak.json`/输出 JSONL。
- 活跃的 `report/performance/README.md` 与 `Rewarder性能数据报告.md` 的 MFU headline、验收表和口径方法改为 26.6%/1.5%、319.3；`CHANGES.md §30` 加更正说明并改值。12-08 的待办审计文档保留当时状态，并在当前交付包的口径对账文件加“MFU 两项现已完成”的复核注记。
- 回退/使用建议：所有引用必须写明“相对自测 bf16 稠密 GEMM 代理峰值、估算稠密 FLOPs / 端到端 wall”，不能泛称“本卡真实 MFU”。

## Verification

- `peak.json` 可复核到三个形状中位：8192³ 295.4、4096³ 302.3、16384³ 319.3 TFLOPS；原始 16384³ 记录 `iters=10`，而补采记录文字称三形状计时30次，未找到逐次原始日志/基准脚本，需补齐。
- terminal 原始输入/输出为 300 条、prompt 979203、decode 300；以 wall158 得聚合 339.23 TFLOPS、每 die84.81，算得 25.2%/26.6%/28.7% 三个分母口径。`run.log` 打印 wall157 s、指标 JSON 取158 s，1 s 差异仍未解释。
- **工具复算（2026-12-24）**：用修正后的 `collect_metrics.py` 对 300 条 `terminal300_wall_out.jsonl`、`power_terminal.csv`、wall158、replicas4 重算，MFU 相关字段为 `tflops_aggregate=339.2`、`tflops_per_die=84.8`、`mfu_per_die_vs_measured_peak=0.266`、`peak_tflops_ref=319.3`，与修正后的 `evidence/metrics_terminal.json` 一致（该旧输入变体的延迟/TTFT 与正式 timing 产物不同，本次只改 MFU 分母）。
- **交付机检（2026-12-24）**：`flora_npu_delivery/tools/check_metrics.py` 中“MFU（每 die，最新分母319.3）”与“MFU 分母(TFLOPS)”两项均 PASS；全检仍为 PASS 8 / FAIL 1 / MISSING 2，余项是长稳轮数和 8 die 证据缺失，与本条 MFU 整改无关，不能写“交付全检通过”。
- 证据为 `peak.json`、原始 terminal 指标与报告重算；属于单次聚合与实测摘要，无独立 NPU 复跑或 profiler 硬件计数器。
- 旧 `采集脚本默认337`、`metrics_terminal=0.252/337`、`metrics_rubric=0.014/337`、活跃报告 `25.2%/1.4%` 的残洞已修；原始逐次基准与 wall 1 s 差异仍未闭环。

## Limits

- 仍然只是估算：FLOPs 未计 attention O(S²)（报告称<2%，非 profiler 计数），wall 158 s 含加载/合并/CPU 空转；不是 INT8 峰值利用率、厂商标称峰值或稳态纯计算效率。
- 319.3 只是三个形状里的最高中位 BF16 稠密 GEMM 代理，不是绝对硬件极值；terminal 实际部署是 W8A8 MLP+单 token 约束解码，分子/分母口径需随之注明。
- 仍未补齐 16384³ `iters=10` 与文字30次的矛盾、逐次 log/基准脚本/warmup 记录；`run.log` wall157 与 JSON158 的 1 s 差异未解释。没有新跑 NPU 基准，不能事后伪造这组原始证据。
- 个别日期较早的审计/历史快照仍保留旧 337 或“待更正”原文作为当时追溯；当前活跃工具/指标/报告/CHANGES §30 已更正，但若要声称“仓库和历史归档零旧值”仍不成立。
- 当前标 `reproduced`：修正值可由 `peak.json` 与 terminal 原始 token/wall 复算，报告与活跃工具/指标口径已统一到 319.3，适用范围已限定为自测 BF16 稠密 GEMM 代理的估算 MFU；原始逐次基准/差异解释仍是未闭环证据，待补齐后可再考虑 `verified`。不能说“MFU 提升了1.4个百分点”。
