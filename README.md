# NPU Adapt Experience

面向 AI 检索与复用的开源 NPU 模型适配经验库：**把真实踩过的坑写成短小、固定结构、带证据边界的原子经验。**

**硬性收录范围：只接受真实 NPU 适配过程中实际遇到的问题（`kind: fix`），或有基线、有实测、有正确性回归的优化点（`kind: optimization`）。** 通用教程、论文笔记、新闻、泛泛最佳实践、未经实测的优化点子等一律禁止提交；详情见 [TAXONOMY.md 的收录范围](TAXONOMY.md#0-收录范围硬性准入)。

- 仓库：[npu-adapt/npu-adapt-experience](https://github.com/npu-adapt/npu-adapt-experience)
- 当前阶段：首批可复验经验（FlashOCCV2 鱼眼泊车定制）
- 许可：[Apache License 2.0](LICENSE)

首批内容位于 `flashocc/flashoccv2+custom.fisheye.r1/atlas-900-a3-ascend-910c/`：7 条 `Experience`（训练 CPU 侧 3、训练 NPU 侧 3、推理 CPU 侧 1；推理 NPU 侧暂无独立条目），以及一个小型 `metadata.json`。归档中的 `verified` 表示原始贡献者有实测，不代表本仓库独立复跑。

## 怎么定位

```text
模型 → 版本 → 硬件目标 → 训练 / 推理 → CPU 侧 / NPU 侧
```

```text
models/
└── <model>/
    └── <version>/
        ├── metadata.json       # 模型、官方基线、定制后缀、目标与经验清单
        └── <hardware-target>/
            ├── training/{cpu-side,npu-side}/
            └── inference/{cpu-side,npu-side}/
```

**只有一种内容文档：`Experience`。** 不设 `host-advice`、`profile.md`、`case-studies/`、`assets/` 或长迁移报告。图片、时间线、完整日志和长背景留在仓库外原始归档；`index.md` 由 OKF 工具自动维护，不再要求逐条维护仓库级更新日志。

## 版本与模板

- 官方模型用官方版本或 tag。
- 定制模型用 `<官方基线>+custom.<变体>.r<N>`；只有确认基于该官方基线才能这样写。本批为 `flashoccv2+custom.fisheye.r1`（官方基线 `FlashOCCV2`，鱼眼泊车定制 r1，不是官方发布权重）。
- 无法确认官方基线时用 `unversioned+custom.<变体>.r<N>`，记录 `upstream_version: null`、`base_verified: false`。
- CANN、PyTorch、torch_npu、驱动版本不进目录名，记录在每条经验的 `stack_*` 字段。

每条 `Experience` 的 frontmatter 字段固定：

```text
type, kind, id, title, summary, model, version, target, stage, side,
category, status, tags, stack_npu, stack_os, stack_python, stack_cann,
stack_driver, stack_torch, stack_torch_npu, stack_framework, updated
```

`kind` 只能是 `fix`（适配中实际遇到的问题）或 `optimization`（实测有效的优化点），其他内容禁止提交；后者可配合 `category: performance`。

正文只有五个固定二级标题，顺序不变：

```text
## Context
## Analysis
## Change
## Verification
## Limits
```

`Context` 写场景、条件、目标或基线；`Analysis` 写根因或瓶颈依据；`Change` 写修复或优化；`Verification` 写回归和测量结果；`Limits` 写边界。一条只讲一个根因或修复/优化决策，建议不超过约 150 行。完整字段词表、目录约束和 metadata 格式见 [TAXONOMY.md](TAXONOMY.md)；投稿步骤见 [CONTRIBUTING.md](CONTRIBUTING.md)。

## 治理

- `main` 只接受 PR：至少 1 个非作者批准、必需检查通过、线性历史、Squash only、禁止强推/删除，自动合并关闭；合并后默认保留 head branch。
- 必须通过 `Commit and PR policy` 与 `Validate knowledge base`；每个 PR 必须在描述中用 `Closes #N` / `Fixes #N` / `Resolves #N` / `Refs #N` 关联仓库内真实 issue（不能关联 PR 编号）。提交与 PR 规范见 [docs/COMMIT_CONVENTIONS.md](docs/COMMIT_CONVENTIONS.md)。
- 当前唯一维护者 `@ltluchao` 使用临时的 PR-only 单维护者例外；第二位 Write 评审人加入后应移除。详见 [docs/MERGE_POLICY.md](docs/MERGE_POLICY.md)。
- 内容校验器检查固定模板、字段、metadata、相对链接、OKF 索引与部分公开边界；投稿前必须逐项核对 [TAXONOMY.md 的禁止公开信息红线](TAXONOMY.md#8-禁止公开的信息红线)（凭据、人名/隐私、私有仓库与依赖、内网信息、客户信息、受限内容等）。贡献者须对证据、数字口径、脱敏和授权负责。
- **经验正文禁止隐藏超链接**：不得使用 Markdown 链接/图片、引用式链接、原始 HTML 链接标签或 autolink；内部引用写成反引号里的相对路径，外部来源只能是完整可见的纯文本 URL。校验器会强制拒绝违规写法。

## 交流群

欢迎扫码加入飞书「npu适配经验沟通群」，交流 NPU 适配问题、分享实践或讨论投稿。入群后请遵守 [CONTRIBUTING.md](CONTRIBUTING.md) 的内容与行为要求，不发布他人隐私或受限资料。

![npu适配经验沟通群飞书二维码](assets/community/feishu-group.jpg)

## 许可与声明

本仓库采用 [Apache License 2.0](LICENSE)，版权与第三方名称说明见 [NOTICE](NOTICE)。本项目是社区经验整理，不是华为、昇腾或其他厂商的官方文档、兼容性认证或支持渠道；提及 FlashOCC、CANN、torch_npu、mx_driving 等名称不表示赞助或关联。示例命令可能改变系统状态，请先阅读并在隔离环境备份验证。
