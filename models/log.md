# Directory Update Log

## 2026-12-23
* **Creation**: 收录 SmolVLA 的 [flow matching 逐点对齐受设备侧 RNG 限制：step1 作硬判定，后续步只看分布](/smolvla/lerobot-0.5.2+custom.manipulation.r1/atlas-900-a3-ascend-910c/inference/npu-side/device-rng-limits-pointwise-alignment.md) 经验（fix/reproduced）。
* **Creation**: 收录 Flora v1 的 [Rewarder dense 20 条按历史任务成本做 LPT 分片，离线 makespan 317.4→250.1 s、实测 wall 247 s](/flora/v1/atlas-900-a3-ascend-910c/inference/cpu-side/lpt-cost-aware-sharding-for-rewarder-batches.md) 经验（optimization/reproduced）。
* **Creation**: 收录 Flora v1 的 [Captioner 角色从静态分片改为队列深度反馈双向调度，276.0→81.3 min 但 die 数从 3 变 4](/flora/v1/atlas-900-a3-ascend-910c/inference/cpu-side/queue-depth-feedback-dynamic-role-scheduling.md) 经验（optimization/reproduced）。
* **Creation**: 收录 Flora v1 的 [Captioner 内存帧直传跳过临时 PNG 往返，静态 4+4 非同窗观测 30.12→27.32 min](/flora/v1/atlas-900-a3-ascend-910c/inference/cpu-side/in-memory-frames-bypass-intermediate-png.md) 经验（optimization/reproduced）。
* **Creation**: 收录 Flora v1 的 [Captioner 错峰角色切换限制并发加载，8 die 从 35.45 降到 28.75 min，但收益不能全归错峰](/flora/v1/atlas-900-a3-ascend-910c/inference/cpu-side/stagger-captioner-role-switches-with-max-caption-dies.md) 经验（optimization/reproduced）。
* **Creation**: 收录 Flora v1 的 [标注中间 PNG 无损压缩级别 6→1，128 帧编码 68.26→16.48 s、8 die 端到端 39.95→35.45 min](/flora/v1/atlas-900-a3-ascend-910c/inference/cpu-side/png-lossless-level-6-to-1-for-intermediate-frames.md) 经验（optimization/reproduced）。
* **Creation**: 收录 Flora v1 的 [Rewarder rubric 的 --no-thinking opt-in：单集 job_s 401→6.2 s，10/10 可解析但仅 7/10 同分](/flora/v1/atlas-900-a3-ascend-910c/inference/cpu-side/rubric-no-thinking-decode-and-parser-fallback.md) 经验（optimization/reproduced）。
* **Creation**: 收录 Flora v1 的 [Rewarder 多 die 并行选择：整模型放得下时用数据并行提吞吐，PP2×2 仅作 4 相机 rubric 的容量探针](/flora/v1/atlas-900-a3-ascend-910c/inference/cpu-side/rewarder-parallelism-pipeline-capacity-data-parallel-throughput.md) 经验（optimization/reproduced）。
* **Creation**: 收录 Flora v1 的 [Rewarder dense 开启 W8A8 后 5/5 输出漂移，过程奖励保持 bf16、不要沿用 terminal 量化](/flora/v1/atlas-900-a3-ascend-910c/inference/npu-side/dense-reward-w8a8-output-drift-keep-bf16.md) 经验（fix/reproduced）。
* **Creation**: 收录 Flora v1 的 [FLA 读不到 192 KiB UB 而回退 64 KiB，显式告知容量后单算子 20.4→12.2 ms](/flora/v1/atlas-900-a3-ascend-910c/inference/npu-side/fla-ub-capacity-override-avoids-64kib-fallback.md) 经验（optimization/reproduced）。
* **Creation**: 收录 Flora v1 的 [某版自研 WGO 评测 IoU/吸附/匹配偏差让 F1 虚高，改归档官方脚本并同时标清四种聚合口径](/flora/v1/atlas-900-a3-ascend-910c/inference/cpu-side/official-wgo-eval-protocol-and-aggregate-labels.md) 经验（fix/verified）。
* **Creation**: 收录 Flora v1 的 [标注角色切换加载 OOM：gc/empty_cache 未恢复，exit 42 交 supervisor 新进程重启](/flora/v1/atlas-900-a3-ascend-910c/inference/npu-side/role-switch-oom-exit42-supervisor-restart.md) 经验（fix/verified）。
* **Creation**: 收录 Flora v1 的 [Rewarder 预取 prepare 抛异常后仍补投下一集，避免后续任务级联 KeyError](/flora/v1/atlas-900-a3-ascend-910c/inference/cpu-side/prefetch-future-failure-does-not-cancel-remaining-jobs.md) 经验（fix/verified）。
* **Creation**: 收录 Flora v1 的 [Rewarder terminal 只量化 192 个 MLP Linear：HBM 51→35 GiB，单集 job_s 约降 7%](/flora/v1/atlas-900-a3-ascend-910c/inference/npu-side/terminal-w8a8-mlp-quantization-for-memory-and-latency.md) 经验（optimization/verified）。
* **Creation**: 收录 Flora v1 的 [Rewarder terminal 用 score-prefix 只解一个数字 token，单集 job_s 2.05→1.50 s](/flora/v1/atlas-900-a3-ascend-910c/inference/npu-side/terminal-score-prefix-constrained-decoding.md) 经验（optimization/verified）。

## 2026-12-22
* **Creation**: 收录 YOLO26 多光谱分割定制版本 [8.4.11+custom.multispectral-seg.r1](/yolo26/8.4.11+custom.multispectral-seg.r1/index.md) 在 Atlas 900 A3 / Ascend 910C 的 2 条训练 CPU 侧经验：[DDP 子进程环境注入](/yolo26/8.4.11+custom.multispectral-seg.r1/atlas-900-a3-ascend-910c/training/cpu-side/ddp-subprocess-env-inheritance.md) 与 [显式续训路径](/yolo26/8.4.11+custom.multispectral-seg.r1/atlas-900-a3-ascend-910c/training/cpu-side/explicit-resume-path-npu.md)。
* **Creation**: 收录 FlashOCCV2 鱼眼泊车定制版本 [flashoccv2+custom.fisheye.r1](/flashocc/flashoccv2+custom.fisheye.r1/metadata.json) 在 [Atlas 900 A3 / Ascend 910C](/flashocc/flashoccv2+custom.fisheye.r1/atlas-900-a3-ascend-910c/index.md) 的 7 条固定模板经验：训练 CPU 侧 3、训练 NPU 侧 3、推理 CPU 侧 1；推理 NPU 侧暂无独立条目。仅保留经验、metadata 与自动索引。
* **Added**: 收录 Flora [v1](/flora/v1/metadata.json) 在 [Atlas 900 A3 / Ascend 910C](/flora/v1/atlas-900-a3-ascend-910c/index.md) 的 1 条推理 NPU 侧算子优化经验；其余叶子暂无已发布经验。
* **Added**: 收录 Flora [v1](/flora/v1/metadata.json) 的 [显式前代后改用 FLA/Triton 近似 GDN，Rewarder prefill 单算子再快 1.41–1.81×](/flora/v1/atlas-900-a3-ascend-910c/inference/npu-side/fla-triton-approximate-gdn-kernel.md) 经验（verified）。
* **Added**: 收录 Flora [v1](/flora/v1/metadata.json) 的 [accelerate.dispatch_model 多 die 前向出现层 16 指数放大与 NaN，改用手写连续层块流水线](/flora/v1/atlas-900-a3-ascend-910c/inference/npu-side/replace-accelerate-dispatch-with-contiguous-layer-pipeline.md) 经验（verified）。
