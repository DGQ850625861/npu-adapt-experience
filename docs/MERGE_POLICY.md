# 分支保护与合并规则

本文件记录仓库治理目标与 GitHub 上的实际门禁。规则变更必须通过单独的 `ci(governance): ...` PR，并同步更新本文件与自动检查。

## 1. main 分支门禁

当前生效设置（2026-12-22 更新单维护者例外）：

- Ruleset **`Protect main: PR, policy, linear history`** 为 Active，目标是默认分支 `main`。
- 只能通过 **Pull Request** 合入，禁止直接向 `main` 推送。
- 至少 **1 个非作者批准**；有新提交时自动让旧批准失效，并要求最近一次可评审推送获得批准。
- 必需状态检查 `Commit and PR policy` 与 `Validate knowledge base` 必须为绿色；分支必须与最新 `main` 同步后才允许合并。
- 所有 PR 对话必须已解决。
- 禁止 force push、禁止删除 `main`、要求线性历史。
- **单维护者例外（临时）**：bypass list 仅包含用户 **`@ltluchao`**，模式为 `For pull requests only`。GitHub 不允许作者批准自己的 PR；在第二位评审人加入前，只有 `@ltluchao` 本人可以在确认所有必需检查为绿色、对话已解决并完成自查后，通过 PR 流程手动合并。其他用户、团队、App 和 `Repository admin` 角色均不在 bypass list。
- 除上述例外外，所有贡献者的 PR 都必须获得至少 1 个来自非作者的 Write 成员批准。`@ltluchao` 的 bypass 不是“自己批准”，也不能用于直接推送、强推或删除 `main`；它不改变自动合并开关。
- 自动合并（Auto-merge）暂未启用；如需开启，先用单独的治理 PR 说明触发条件与必需检查。

当前已上线的自动检查：

| 检查 | 作用 |
|---|---|
| `Commit and PR policy` | PR 标题、PR 内每个提交及 `main` 推送提交必须符合 [COMMIT_CONVENTIONS.md](COMMIT_CONVENTIONS.md) |
| `Validate knowledge base` | 校验固定模板、metadata、相对链接、OKF v0.1 与部分公开边界，已设为必需检查 |

> 内容校验工作流已随 FlashOCC 首批内容合并，并与提交规范检查一起设为 `main` 必需状态检查。

## 2. 合并方式

- **只允许 Squash Merge**：仓库设置与 ruleset 都限制为 squash；一个 PR 在 `main` 上生成一个 Conventional Commit，PR 标题即合并提交标题，PR 描述作为扩展正文保留。
- 关闭 Merge Commit 与 Rebase Merge，避免分叉历史与重复提交。
- 合并后**保留** head branch（仓库关闭了 “Automatically delete head branches”）；分支由作者或维护者按需手动删除。
- 作者不能批准自己的 PR。当前只有一名维护者 `@ltluchao`，其本人 PR 使用上述 PR-only 单维护者例外；其他作者仍须获非作者批准。第二位有 Write 权限的评审人加入后，应及时移除该例外并恢复标准双人规则。
- 自动合并保持关闭，直到治理 PR 明确开启条件；即使开启，也必须保留评审与必需检查。

## 3. 一个 PR 的合并检查单

- [ ] 标题符合 `<type>(<scope>): <subject>`；每个提交也符合提交规范。
- [ ] PR 描述使用 `Closes #N`、`Fixes #N`、`Resolves #N` 或 `Refs #N` 关联至少一个当前仓库的真实 issue；关联 PR 编号、无效/不存在编号或无关 issue 均不得合并。
- [ ] 一个 PR 聚焦一个主题；目录迁移与内容更新尽量拆开。
- [ ] 内容符合硬性收录范围：`kind: fix` 必须是真实 NPU 适配中实际遇到的问题及已验证修复/规避；`kind: optimization` 必须有基线、同口径实测与正确性回归。教程、论文笔记、新闻、泛泛最佳实践、假设问题或无实测的优化点子等不符合范围的内容，必须拒收而不是合并。
- [ ] 描述包含：影响范围（模型/官方版本/训练或推理/CPU 或 NPU 侧）、证据与验证、已知限制、公开边界检查。
- [ ] 必需检查全绿，分支与 `main` 同步，没有待解决对话。
- [ ] 至少一个非作者批准；有新提交后重新确认。若作者是唯一维护者 `@ltluchao`，则确认检查全绿、对话已解决并在 PR 中说明使用单维护者例外。
- [ ] 不包含凭据、真实内网信息、个人数据、未授权模型/数据/日志或无关大文件。
- [ ] 经验正文不含任何隐藏超链接：无 Markdown 链接/图片、引用式链接、HTML 链接标签或 autolink；内部引用仅为反引号相对路径，外部来源为完整可见纯文本 URL 且必要、可信。
- [ ] 使用 **Squash and merge**；合并后确认提交标题与内容符合预期；head branch 默认保留，可事后手动删除。

## 4. 例外与恢复

- 紧急回滚：同样使用 `revert(<scope>): ...` 的 PR，并优先由非作者批准。无人可评审时，仅 `@ltluchao` 可按单维护者例外在确认必需检查全绿后手动合并；其他账号不得绕过。
- 不得绕过必需检查来“先合并再修 CI”；先修检查或回退导致失败的改动。
- 规则和要求如需调整，先改本文件并提交 PR；有第二位评审人时须由非作者批准，只有 `@ltluchao` 时可按单维护者例外手动合并，再改 GitHub 设置；记录生效日期与实际值。
- 分支保护不是内容正确性的替代：机器人检查只验证格式与仓库规则，技术结论仍需要人工评审证据。

## 5. 本地验证

```bash
# 提交规范脚本的单元测试
python -m unittest tests.test_commit_message -v

# 检查本次分支上的所有提交
python scripts/check_commit_message.py --kind commit --range origin/main..HEAD

# 检查 PR 标题（在本地手动传入）
python scripts/check_commit_message.py --kind pr-title --message "docs(governance): describe merge policy"
```
