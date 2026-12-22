# 贡献指南

感谢你愿意把真实适配经验贡献给社区。我们更看重**可复验、边界清楚、可公开**，而不是篇幅或“绝对正确”的语气。提交前请先读 [TAXONOMY.md](TAXONOMY.md)、[docs/EVIDENCE.md](docs/EVIDENCE.md) 和 [docs/COMMIT_CONVENTIONS.md](docs/COMMIT_CONVENTIONS.md)。

## 1. 先确定放在哪里

按 `模型 → 版本 → 训练 / 推理 → CPU 侧 / NPU 侧` 定位。

- **模型目录**：稳定的模型族标识，例如 `models/flashocc/`。
- **版本目录**：
  - 官方模型用官方版本/tag，例如 `v1.2.0` 或规范化后的 `flashoccv2`；
  - 定制模型用 `官方版本+custom.<变体>.r<N>`，例如 `flashoccv2+custom.fisheye.r1`；
  - 不能确认官方基线时用 `unversioned+custom.<变体>.r<N>`，在元数据写 `upstream_version: null`、`base_verified: false`；
  - **不要自造官方版本号**，不要把 CANN/torch_npu/驱动版本拼进模型版本目录。
- **阶段与侧**：
  - `training/cpu-side/` 或 `training/npu-side/`；
  - `inference/cpu-side/` 或 `inference/npu-side/`。
- **一条具体经验直接放入叶子目录**，不要放进 `experiences/` 子目录。
- **不再提交 `host-advice`**。宿主机侧的分析请写入对应的 CPU 侧或 NPU 侧经验；阶段与侧的选择见分类规范。
- 端到端叙事、跨阶段推理和多张图放版本级 `case-studies/`，不要复制多份叶子经验。

## 2. 新增或更新一个版本

从与 `main` 同步的分支开始，复制 [docs/templates](docs/templates/README.md) 中的模板：

1. 新建 `<model>/<version>/metadata.json`、`profile.md`；
2. 在合适的 `training|inference/cpu-side|npu-side` 下新增 `<experience-slug>.md`；
3. 如有端到端案例，在 `case-studies/` 新增文档和配图；
4. 更新 metadata 的 `documents` 清单；
5. 按 [TAXONOMY.md](TAXONOMY.md) 生成/更新 OKF `index.md`，并向 `log.md` 追加一条记录；
6. 运行仓库校验和提交规范检查（见第 5 节）。

版本号只在模型基线变化时升级；补文档、纠错或补验证证据请更新原目录内容，不新建 `rN`。

## 3. 内容要求

- 一条经验聚焦一个可独立检索的问题，标题避免“问题记录”“适配总结”这类无法检索的泛称。
- 必须写清模型/版本、阶段、侧、问题域、状态和验证栈。
- 现象保留关键原文和阶段；不要只给大段日志。对账号、主机、内网地址、绝对路径、客户名、模型敏感信息脱敏。
- 事实、假设、已验证根因和仍未知的部分分开写。
- 修复给最小改动与取舍，不只写“改了这个变量”；需要回滚时说明。
- 验证写清基线、规模、步数/轮次、对照与统计口径；没有复测的指标标为未验证，不承诺通用提升。
- 保留原始边界：未验证版本/硬件/模式、外部依赖、许可证/数据授权与已知反例。

## 4. 提交与 Pull Request

- 禁止直接向 `main` 推送。使用描述性分支名，例如 `docs/readme-and-taxonomy`、`feat/flashocc-unversioned-fisheye`。
- 每个提交及 PR 标题都必须是 `<type>(<scope>): <subject>`；示例：`docs(repo): add project README and taxonomy`。
- PR 标题就是 Squash 后的最终提交标题；在描述里说明改了什么、影响范围、证据来源与验证、已知限制、公开边界检查。
- 一个 PR 尽量只做一件事：建议把“规则/目录迁移”和“技术结论更新”拆开，避免机械 diff 掩盖事实变更。
- 所有对话必须解决，分支需与 `main` 同步，只允许 Squash Merge。作者不能批准自己的 PR。

当前门禁与实际合并规则以 [docs/MERGE_POLICY.md](docs/MERGE_POLICY.md) 为准：至少 1 个非作者批准、`Commit and PR policy` 必需检查通过、线性历史、自动合并关闭。首位维护者 `@ltluchao` 的临时 PR-only 例外仅适用于其本人，不代表其他贡献者可绕过审批。

## 5. 本地验证

提交规范检查总是适用：

```bash
python -m unittest tests.test_commit_message -v
python scripts/check_commit_message.py --kind commit --range origin/main..HEAD
```

仓库内容校验器上线后会检查目录、frontmatter、metadata、相对链接、OKF 索引等；在它尚未合入 `main` 时，请人工核对所有相对链接与模板字段，不能把“CI 没报错”当作内容正确性证明。

## 6. 隐私、版权和生成内容

- 不提交凭据、真实内网地址、账号、客户数据、未获授权分发的模型权重、数据集、日志或专有代码。
- 引用外部内容需给出原始链接和许可证边界；不要大段复制受限材料。自己的原始表述、命令与配置骨架优先。
- 使用 AI 辅助整理不违规，但投稿者对事实与可公开性负责；必须删除模型臆测，验证关键结论，不能把生成内容伪装成独立实验证据。
- 发现敏感信息误提交时停止公开传播，按 [SECURITY.md](SECURITY.md) 私下报告，并在处置后轮换已暴露凭据。

## 7. 许可证

提交贡献即表示你同意以仓库的 [Apache License 2.0](LICENSE) 发布，并确认你有权贡献该内容。不要提交与仓库许可证不兼容的代码或附件。
