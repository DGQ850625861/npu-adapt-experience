# NPU Adapt Experience

> **把模型迁移到 NPU 时真正踩过的坑，整理成可检索、可复验、带适用边界的工程经验。**

NPU Adapt Experience 是一个面向 **NPU 模型适配**的开源知识库。它关注的不只是“最后怎么改”，还包括：在什么模型和版本上、处于训练还是推理阶段、问题发生在 CPU 侧还是 NPU 侧、根因证据是什么，以及结论在哪些情况下不成立。

- **仓库**：[npu-adapt/npu-adapt-experience](https://github.com/npu-adapt/npu-adapt-experience)
- **当前阶段**：项目初始化与内容整理中
- **许可**：[Apache License 2.0](LICENSE)

> **当前内容状态**：仓库治理、提交规范和单维护者审批流程已经上线。首批 FlashOCC 鱼眼泊车定制案例及经验正在确认官方基线版本号并按本文结构整理，**尚未作为正式知识条目发布**；README 中的目录示例是约定格式，不代表已有对应记录。首批内容的来源与公开边界见 [docs/PROVENANCE.md](docs/PROVENANCE.md)。

## 我们想解决什么问题

模型迁到 NPU 后，真正耗时的常常不是“跑一条命令”，而是：

- 报错栈落在框架深处，根本看不出是 dtype、ABI、autograd 还是环境问题；
- 同一段代码在单卡能跑、多卡就崩，在 GPU 正常、NPU 上却精度偏移；
- 一份经验没有写清 CANN、驱动、模型或拓扑，换一个版本就完全失效；
- 案例只放了最终数字，却没说明基线是否同一权重、同一数据、同一统计口径。

这个项目希望把散落的现场经验沉淀成**有证据、有边界、可被下一个人复核**的公共资产。

## 内容如何组织

我们按下面的顺序定位知识：

```text
模型 → 版本 → 训练 / 推理 → CPU 侧 / NPU 侧
```

规划中的目录结构：

```text
models/
└── <model-slug>/
    └── <version-slug>/
        ├── profile.md                 # 版本概况、验证环境、关键结果与边界
        ├── metadata.json              # 机器可读的模型、版本与文档清单
        ├── training/
        │   ├── cpu-side/              # 训练阶段的宿主机侧经验
        │   └── npu-side/              # 训练阶段的 NPU 侧经验
        ├── inference/
        │   ├── cpu-side/              # 推理评估的数据与宿主机侧经验
        │   └── npu-side/              # 推理阶段的 NPU 侧经验
        └── case-studies/              # 跨阶段共享的端到端案例与配图
```

**不再单设 `host-advice` 目录。** 某个具体 host 上可复用的判断，直接写入对应阶段、对应侧的经验正文；硬件、驱动、CANN、框架与拓扑记录在版本概况和每条经验的验证环境里。单个问题只归属一个主要侧，跨侧关联使用相对链接。

| 位置 | 收什么 |
|---|---|
| `training/cpu-side/` | 宿主机内存、DataLoader、数据路径与 NFS、启动入口、HCCL 控制面等训练侧问题 |
| `training/npu-side/` | 设备算子与反向、dtype、集合通信数据面、HBM 与训练精度等 NPU 侧问题 |
| `inference/cpu-side/` | 权重/样本清单、GT 版本、预处理/后处理、评估数据口径等推理评估侧问题 |
| `inference/npu-side/` | 推理链路中的设备算子、dtype、分布式评估聚合与精度问题 |

完整规则见 [TAXONOMY.md](TAXONOMY.md)。

## 版本号怎么定义

版本目录表达的是**模型基线**，不是本知识库的修订号，也不是 CANN、torch_npu 或驱动的版本。

- **官方模型**：使用官方发布版本或 tag，不强制改写成语义化版本。
- **定制模型**：使用 `官方版本+custom.<变体>.r<N>`，例如：
  ```text
  flashoccv2+custom.fisheye.r1
  ```
  其中 `+` 后的部分声明这是定制派生基线，不是官方发布。只有当官方基线已经确认时才允许写该前缀。
- **无法确认官方基线**：明确使用：
  ```text
  unversioned+custom.fisheye.r1
  ```
  并在元数据中记录 `upstream_version: null`、`base_verified: false`，不能编造官方版本。
- `r1`、`r2` 等修订号只在模型权重、结构、输入输出或关键预处理基线发生变化时递增；只更新文档不升级模型版本。
- CANN、PyTorch、torch_npu、驱动等属于**验证环境**，写在 `profile.md` 和每条经验的 `verified_stack` 中。

## 一条好经验包含什么

我们优先收录真实发生过、能给出证据、并且边界清楚的问题，而不是泛化的“最佳实践”清单。

- **定位**：模型、版本、训练/推理阶段、CPU 侧/NPU 侧、问题域。
- **环境**：硬件/拓扑、OS/架构、Python、CANN、驱动、框架与扩展版本。
- **现象**：可检索的原始报错、出现阶段、最小复现条件。
- **定位过程**：怀疑过什么、如何验证、排除了哪些误判。
- **根因与修复**：机制解释、可落地代码/命令骨架、方案取舍与回滚。
- **验证**：规模、轮次、对照与判据；精度和性能数字必须带口径。
- **边界**：未验证版本、未覆盖指标、归因假设，以及什么时候不要照搬。

证据等级、事实与判断的区分、公开脱敏要求见 [docs/EVIDENCE.md](docs/EVIDENCE.md)。

## 仓库治理与贡献

- **所有改动通过 Pull Request 合入 `main`**，禁止直接推送、强推或删除 `main`。
- 至少需要 1 个非作者批准；有新提交时旧批准失效，最近一次可评审推送必须重新批准。
- 必须通过 `Commit and PR policy`，要求 PR 标题和 PR 内每个提交符合 [提交规范](docs/COMMIT_CONVENTIONS.md)。
- 只允许 **Squash Merge**，要求线性历史、必需检查通过且分支与 `main` 同步、对话已解决；**自动合并保持关闭**。
- 当前唯一的维护者 `@ltluchao` 有一个**临时、仅限 PR 流程**的单维护者例外，详见 [合并规则](docs/MERGE_POLICY.md)。第二位有 Write 权限的评审人加入后应移除该例外。
- 仓库的 GitHub Team 为 [`npu-adapt/maintainers`](https://github.com/orgs/npu-adapt/teams/maintainers)，目前成员为 `@ltluchao`，对仓库具有 Write 权限。

准备贡献前请阅读：

- [CONTRIBUTING.md](CONTRIBUTING.md)：如何选择目录、填写模板、提交与评审；
- [TAXONOMY.md](TAXONOMY.md)：版本命名、阶段/侧归属、文档类型与元数据；
- [docs/EVIDENCE.md](docs/EVIDENCE.md)：证据、数字口径与脱敏要求；
- [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) 与 [SECURITY.md](SECURITY.md)。

## 当前进度与下一步

- [x] 建立 GitHub Organization `npu-adapt` 并迁入仓库
- [x] 启用 `main` 保护、必需检查、审批、Squash-only 与提交规范
- [x] 统一 README、目录规则与社区文档
- [ ] 确认 FlashOCC 鱼眼定制模型的官方基线版本；无法确认时采用 `unversioned+custom.fisheye.r1`
- [ ] 按最终结构迁移 FlashOCC 案例与经验，补齐 OKF 索引、完整仓库校验器与 CI
- [ ] 邀请第二位评审人，移除单维护者临时例外

更长期的方向见 [ROADMAP.md](ROADMAP.md)，变更记录见 [CHANGELOG.md](CHANGELOG.md)。

## 许可证与声明

- 本仓库内容与脚本采用 [Apache License 2.0](LICENSE)，版权与第三方名称说明见 [NOTICE](NOTICE)。
- 本项目是社区经验整理，**不是华为、昇腾或其他厂商的官方文档、兼容性认证或支持渠道**。Ascend、CANN、torch_npu、mx_driving、FlashOCC 等名称归其各自权利人，提及不代表赞助、认证或关联。
- 文档中的命令与补丁片段必须先阅读、理解并在隔离环境备份验证；不同软件栈与硬件组合可能导致不同结果。许可证中的免责条款同样适用。
