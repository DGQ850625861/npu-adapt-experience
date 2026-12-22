<!-- description: 训练 CPU 侧：宿主机启动入口、控制面网络与数据路径。 -->

# Concepts

* [HCCL 控制面与数据面混淆：HCCS 被误判为 TCP/RoCE](hccl-control-plane-vs-data-plane-hccs-misdiagnosis.md)
* [NPU 单卡训练 launcher=none 必败：mmcv 硬编码校验 cuda:0 字面量](mmcv-cuda0-literal-check-use-torchrun.md)
* [多机训练 FileNotFoundError：容器符号链接 + NFS 未挂载](multinode-nfs-symlink-data-path-fix.md)
