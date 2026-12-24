<!-- description: Flora Rewarder 推理 CPU 侧经验。 -->

# Concepts

* [Captioner 内存帧直传跳过临时 PNG 往返，静态 4+4 非同窗观测 30.12→27.32 min](in-memory-frames-bypass-intermediate-png.md)
* [Rewarder dense 20 条按历史任务成本做 LPT 分片，离线 makespan 317.4→250.1 s、实测 wall 247 s](lpt-cost-aware-sharding-for-rewarder-batches.md)
* [MFU 分母误用 prefill 形状峰值 337 TFLOPS，改实测稠密 GEMM 319.3 后 terminal 为 26.6%；工具与报告已同步，逐次基准仍缺](mfu-denominator-dense-gemm-peak.md)
* [某版自研 WGO 评测 IoU/吸附/匹配偏差让 F1 虚高，改归档官方脚本并同时标清四种聚合口径](official-wgo-eval-protocol-and-aggregate-labels.md)
* [标注中间 PNG 无损压缩级别 6→1，128 帧编码 68.26→16.48 s、8 die 端到端 39.95→35.45 min](png-lossless-level-6-to-1-for-intermediate-frames.md)
* [Rewarder 预取 prepare 抛异常后仍补投下一集，避免后续任务级联 KeyError](prefetch-future-failure-does-not-cancel-remaining-jobs.md)
* [Captioner 角色从静态分片改为队列深度反馈双向调度，276.0→81.3 min 但 die 数从 3 变 4](queue-depth-feedback-dynamic-role-scheduling.md)
* [Rewarder 多 die 并行选择：整模型放得下时用数据并行提吞吐，PP2×2 仅作 4 相机 rubric 的容量探针](rewarder-parallelism-pipeline-capacity-data-parallel-throughput.md)
* [Rewarder rubric 的 --no-thinking opt-in：单集 job_s 401→6.2 s，10/10 可解析但仅 7/10 同分](rubric-no-thinking-decode-and-parser-fallback.md)
* [Captioner 错峰角色切换限制并发加载，8 die 从 35.45 降到 28.75 min，但收益不能全归错峰](stagger-captioner-role-switches-with-max-caption-dies.md)
