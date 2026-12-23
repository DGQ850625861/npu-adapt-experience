<!-- description: Flora Rewarder 推理 CPU 侧经验。 -->

# Concepts

* [某版自研 WGO 评测 IoU/吸附/匹配偏差让 F1 虚高，改归档官方脚本并同时标清四种聚合口径](official-wgo-eval-protocol-and-aggregate-labels.md)
* [Rewarder 预取 prepare 抛异常后仍补投下一集，避免后续任务级联 KeyError](prefetch-future-failure-does-not-cancel-remaining-jobs.md)
* [Rewarder 多 die 并行选择：整模型放得下时用数据并行提吞吐，PP2×2 仅作 4 相机 rubric 的容量探针](rewarder-parallelism-pipeline-capacity-data-parallel-throughput.md)
* [Rewarder rubric 的 --no-thinking opt-in：单集 job_s 401→6.2 s，10/10 可解析但仅 7/10 同分](rubric-no-thinking-decode-and-parser-fallback.md)
