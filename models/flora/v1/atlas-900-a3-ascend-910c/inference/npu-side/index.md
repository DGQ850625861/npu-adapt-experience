<!-- description: Flora Rewarder 推理 NPU 侧经验。 -->

# Concepts

* [Flora Rewarder GDN prefill 的 solve_triangular 路径慢约 19×，改用显式前代](gdn-forward-substitution-for-slow-triangular-solve.md) - 纯 PyTorch GDN 路径从 solve_triangular 切到已有显式前代分支，并限定数值与适用范围。
* [显式前代后改用 FLA/Triton 近似 GDN，Rewarder prefill 单算子再快 1.41–1.81×](fla-triton-approximate-gdn-kernel.md) - 在已能运行的 Rewarder 纯 PyTorch GDN 路径上启用 FLA/Triton 内核，T=2822/3995 的 GDN 调用由显式前代 21.9/28.7 ms 降到 12.1/20.3 ms，但输出是近似的；300 集分数 298/300 相同，不能当作无损替换。
* [accelerate.dispatch_model 多 die 前向出现层 16 指数放大与 NaN，改用手写连续层块流水线](replace-accelerate-dispatch-with-contiguous-layer-pipeline.md) - Rewarder 在 4 die 上使用 accelerate.dispatch_model 时 BF16 从层 16 起数值逐层放大并出现 NaN；改用手写连续层块 PP、只跨卡搬前向输入后恢复有效输出，300 集 score 与 4 副本 300/300 相同。
