<!-- description: Flora Rewarder 推理 NPU 侧经验。 -->

# Concepts

* [Rewarder dense 开启 W8A8 后 5/5 输出漂移，过程奖励保持 bf16、不要沿用 terminal 量化](dense-reward-w8a8-output-drift-keep-bf16.md)
* [Qwen3.5 增量解码显式传 M-RoPE position_ids，避免缓存长度与单 token 错位](explicit-mrope-position-ids-for-incremental-decode.md)
* [显式前代后改用 FLA/Triton 近似 GDN，Rewarder prefill 单算子再快 1.41–1.81×](fla-triton-approximate-gdn-kernel.md)
* [FLA 读不到 192 KiB UB 而回退 64 KiB，显式告知容量后单算子 20.4→12.2 ms](fla-ub-capacity-override-avoids-64kib-fallback.md)
* [Flora Rewarder GDN prefill 的 solve_triangular 路径慢约 19×，改用显式前代](gdn-forward-substitution-for-slow-triangular-solve.md)
* [accelerate.dispatch_model 多 die 前向出现层 16 指数放大与 NaN，改用手写连续层块流水线](replace-accelerate-dispatch-with-contiguous-layer-pipeline.md)
* [标注角色切换加载 OOM：gc/empty_cache 未恢复，exit 42 交 supervisor 新进程重启](role-switch-oom-exit42-supervisor-restart.md)
* [Rewarder terminal 用 score-prefix 只解一个数字 token，单集 job_s 2.05→1.50 s](terminal-score-prefix-constrained-decoding.md)
* [Rewarder terminal 只量化 192 个 MLP Linear：HBM 51→35 GiB，单集 job_s 约降 7%](terminal-w8a8-mlp-quantization-for-memory-and-latency.md)
