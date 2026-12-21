# 分支保护与合并规则

本文件记录仓库治理目标与 GitHub 上的实际门禁。规则变更必须通过单独的 `ci(governance): ...` PR，并同步更新本文件与自动检查。

## 1. main 分支门禁

当前生效设置（2026-12-21 已在 GitHub 仓库配置）：

- Ruleset **`Protect main: PR, policy, linear history`** 为 Active，目标是默认分支 `main`。
- 只能通过 **Pull Request** 合入，禁止直接向 `main` 推送。
- 至少 **1 个非作者批准**；有新提交时自动让旧批准失效，并要求最近一次可评审推送获得批准。
- 必需状态检查 `Commit and PR policy` 必须为绿色；分支必须与最新 `main` 同步后才允许合并。
- 所有 PR 对话必须已解决。
- 禁止 force push、禁止删除 `main`、要求线性历史。
- `Repository admin` 角色被列入 bypass，**仅限 Pull Request 流程**（`For pull requests only`），用于维护者在无人可评审时处理发布或紧急恢复；不能借此直接向 `main` 推送。日常内容 PR 不得绕过评审/检查，绕过操作保留在 PR 时间线中供审计。
- 自动合并（Auto-merge）暂未启用；如需开启，先用单独的治理 PR 说明触发条件与必需检查。

当前已上线的自动检查：

| 检查 | 作用 |
|---|---|
| `Commit and PR policy` | PR 标题、PR 内每个提交及 `main` 推送提交必须符合 [COMMIT_CONVENTIONS.md](COMMIT_CONVENTIONS.md) |
| `Validate knowledge base` | 内容落地后启用：校验目录/元数据/链接/OKF v0.1 |

> 仓库初始化时先启用提交规范门禁；内容校验工作流随正式内容 PR 一起合并，届时必须把它加入 `main` 的必需状态检查。这里不把尚未上线的检查说成已经生效。按仓库初始化计划，这一阶段只推送了治理基线，业务内容与 `Validate knowledge base` 尚未上线。

## 2. 合并方式

- **只允许 Squash Merge**：仓库设置与 ruleset 都限制为 squash；一个 PR 在 `main` 上生成一个 Conventional Commit，PR 标题即合并提交标题，PR 描述作为扩展正文保留。
- 关闭 Merge Commit 与 Rebase Merge，避免分叉历史与重复提交。
- 合并后自动删除 head branch；合并前可启用 “Automatically delete head branches”。
- 作者不能批准自己的 PR。`Repository admin` 的 PR-only bypass 只用于发布/恢复；常规内容 PR 仍需第二人批准。当前只有一名维护者时，不应把日常内容更新当作“紧急绕过”。
- 自动合并保持关闭，直到治理 PR 明确开启条件；即使开启，也必须保留评审与必需检查。

## 3. 一个 PR 的合并检查单

- [ ] 标题符合 `<type>(<scope>): <subject>`；每个提交也符合提交规范。
- [ ] 一个 PR 聚焦一个主题；目录迁移与内容更新尽量拆开。
- [ ] 描述包含：影响范围（模型/官方版本/训练或推理/CPU 或 NPU 侧）、证据与验证、已知限制、公开边界检查。
- [ ] 必需检查全绿，分支与 `main` 同步，没有待解决对话。
- [ ] 至少一个非作者批准；有新提交后重新确认。
- [ ] 不包含凭据、真实内网信息、个人数据、未授权模型/数据/日志或无关大文件。
- [ ] 使用 **Squash and merge**；合并后确认提交标题与内容符合预期，并删除分支。

## 4. 例外与恢复

- 紧急回滚：使用 `revert(<scope>): ...` 的 PR；若仓库不可用，管理员可临时绕过并在事后补记原因、影响与恢复 PR。
- 不得绕过必需检查来“先合并再修 CI”；先修检查或回退导致失败的改动。
- 规则和要求如需调整，先改本文件、提交 PR、通过评审后再改 GitHub 设置；记录生效日期与实际值。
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
