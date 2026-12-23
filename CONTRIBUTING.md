# 贡献指南

本仓库面向 AI 检索：请提交**原子、短小、可复验、可公开**的经验，而不是长篇报告。先读 [TAXONOMY.md](TAXONOMY.md) 与 [提交规范](docs/COMMIT_CONVENTIONS.md)。

**只允许提交两类内容：**

- `kind: fix`：真实 NPU 适配过程中实际遇到的问题，以及已验证的修复或规避；
- `kind: optimization`：已运行适配链路上的优化点，带基线、同口径前后实测和正确性回归。

通用教程、论文笔记、新闻、泛泛最佳实践、假设出来的问题、没有实测的优化点子等**禁止提交 PR**。不确定是否在范围内，先发 issue/discussion 说明具体问题或实测依据并等待维护者确认；详见 [TAXONOMY.md 的硬性收录范围](TAXONOMY.md#0-收录范围硬性准入)。

## 新增或修改经验

1. 按 `模型 → 版本 → 硬件目标 → 训练/推理 → CPU 侧/NPU 侧` 定位；目录命名与版本来源按 [TAXONOMY.md](TAXONOMY.md)。
2. 复制 [TAXONOMY.md](TAXONOMY.md#5-唯一固定模板experience) 的固定模板，填全 frontmatter 与 `Context`、`Analysis`、`Change`、`Verification`、`Limits` 五个标题；不增加其他二级标题，未知环境写 `unknown`。
3. 把经验正文放到对应叶子目录。新增普通经验不需要修改 `metadata.json`；只有新建或调整模型版本、官方基线和硬件目标时才更新版本 metadata。
4. 用 OKF 工具生成/更新 `index.md`；保持目录结构、链接与索引一致。不需要逐条编辑 `log.md`，也不需要为了新增经验修改测试里的统计数。
5. 本地运行：

   ```bash
   python scripts/validate_repo.py
   python -m unittest discover -s tests -v
   python scripts/check_commit_message.py --kind commit --range origin/main..HEAD
   ```

## 内容底线

- **一条经验一个根因或修复决策**；建议不超过约 150 行。长日志、时间线、图片、背景放仓库外。
- `kind` 只能取 `fix` 或 `optimization`。`Context` 写场景、条件、失败或调优目标/基线；`Analysis` 区分事实与推断，写根因或性能瓶颈依据；`Change` 给修复或优化代码/命令；`Verification` 写对照、规模、统计口径、证据级别；`Limits` 写未验证版本、硬件、模式与失效条件。格式校验通过不等于范围合格，维护者仍需按准入规则复核。
- 数字必须有基线/口径，不编造；`verified` 需要实测依据，不代表独立复跑或适用于所有环境。
- **禁止在经验正文里添加隐藏超链接**：不写 `[显示文字](目标)`、`![图片](目标)`、引用式链接、原始 HTML 链接/图片/iframe 或 `autolink`。内部引用只用反引号包住相对路径（如 `` `../npu-side/xxx.md` ``）；外部来源只能用完整、原始、可见的纯文本 URL，禁止短链/重定向和欺骗性锚文本。自动校验会拒绝 Markdown 链接/图片及 HTML 链接标签。
- 脱敏：投稿前逐项对照 [TAXONOMY.md 的禁止公开信息红线](TAXONOMY.md#8-禁止公开的信息红线)，尤其注意凭据、人名/个人隐私、私有仓库与依赖识别信息、内网拓扑、客户/项目代号和受限模型/数据/日志；不确定就先删除或问维护者。发现误公开先限制可见性、撤销并轮换凭据，再清理历史。

## 提交与评审

- 不直接推送 `main`；每个提交和 PR 标题都符合 `<type>(<scope>): <subject>`，细节见 [docs/COMMIT_CONVENTIONS.md](docs/COMMIT_CONVENTIONS.md)。
- **PR 必须关联真实 issue**：在描述中写 `Closes #N`、`Fixes #N`、`Resolves #N` 或 `Refs #N`；没有合适的 issue 时先创建一个（PR 编号不能当作 issue），自动检查会拒绝缺失、无效或不存在于当前仓库的关联。
- 一个 PR 聚焦一件事；描述写影响范围、证据/验证、已知限制与公开边界检查。
- 合并要求见 [docs/MERGE_POLICY.md](docs/MERGE_POLICY.md)：非作者批准、必需检查、对话解决、线性历史、Squash only、自动合并关闭。
- 参与讨论与评审请保持尊重、对事不对人；不得骚扰、歧视或泄露他人隐私。
- 提交贡献即表示同意以 [Apache License 2.0](LICENSE) 发布，并确认有权贡献；AI 辅助整理须人工核对事实与授权，不能把生成内容伪装成实验证据。
