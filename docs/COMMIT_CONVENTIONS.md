# 提交与 PR 命名规范

本仓库采用 [Conventional Commits 1.0.0](https://www.conventionalcommits.org/zh-hans/v1.0.0/) 的提交信息格式。由于 `main` 只接受 **Squash Merge**，**PR 标题就是最终落到 `main` 的提交标题**，因此 PR 标题也必须遵守同一规范。

## 1. 强制格式

```text
<type>(<scope>): <subject>
```

- `type`：必填，只能取下面表格中的小写类型。
- `scope`：必填，用小写英文、数字、点、下划线、连字符和 `/` 表示受影响范围。
- `subject`：必填，简洁说明改了什么、为什么；不超过整行 100 个字符；末尾不加 `.` 或 `。`；冒号后只留一个空格。
- 破坏性变更：在 `)` 后、`:` 前加 `!`，例如 `refactor(models)!: ...`，并在正文 footer 用 `BREAKING CHANGE:` 说明迁移方式。
- 正文可选；有正文时，**第二行必须为空行**，其后写背景、取舍、证据与验证边界。PR 描述可以比提交正文更详细。

提交或 PR 标题不符合上面的 header 格式、类型/范围不合法、超长、末尾带句号，或者正文前缺少空行，自动检查都会失败。

## 2. type 取值

| type | 什么时候用 |
|---|---|
| `feat` | 新增模型/官方版本/经验/案例、目录分支或对使用者可见的新能力 |
| `fix` | 修正错误结论、失效链接、错误代码、校验缺陷或安全问题 |
| `docs` | 只改说明、贡献流程、模板、README 等文档 |
| `refactor` | 调整目录、移动/合并文档、改写结构但不改变技术结论 |
| `test` | 只新增或修改测试 |
| `ci` | 只修改 GitHub Actions、门禁、分支/合并流程等 CI 配置 |
| `build` | 构建、依赖或工具链配置 |
| `chore` | 维护性工作，不改变内容语义 |
| `revert` | 回滚之前的提交，正文写清被回滚的提交与原因 |

新增一条**有技术结论的经验**用 `feat`；纠正已有结论用 `fix`，避免用 `docs` 笼统覆盖内容变更。

## 3. scope 取值

scope 用来定位影响范围，不是自由标签：

- **仓库级**：`repo`、`governance`、`ci`、`tools`、`tests`；
- **模型内容**：`<模型标识>/<版本标识>/<training|inference>/<cpu-side|npu-side>`，例如 `flashocc/flashoccv2/training/npu-side` 或 `flashocc/unversioned+custom.fisheye.r1/training/npu-side`；
- **跨分支/跨模型结构**：`models`、`templates`、`docs`。

scope 只能使用小写 ASCII 字符 `[a-z0-9._+-]`，层级用 `/` 分隔，不能有空段、大写或空格。版本标识中的 `+` 是定制派生版本的分隔符，可以原样出现在 scope 中；其他特殊字符在 scope 中使用符合上述字符集的小写形式。版本语义与目录规则见 [TAXONOMY.md](../TAXONOMY.md)。

## 4. 示例

正确：

```text
feat(flashocc/flashoccv2/training/npu-side): add HCCL float64 guidance
feat(flashocc/unversioned+custom.fisheye.r1/training/npu-side): add operator guidance
fix(flashocc/v1.2.0/inference/cpu-side): correct GT version constraint
refactor(models): split training and inference branches
docs(governance): explain squash-only merge policy
ci(repo): enforce commit policy checks
test(tools): cover malformed commit headers
```

带正文与破坏性说明：

```text
refactor(models)!: restructure official model versions

Move content from the draft tree into official-version directories.
Update metadata and cross-links in the same change.

BREAKING CHANGE: paths under models/ have changed; update saved links.
```

不合规：

```text
add docs                         # 没有 type(scope) 与冒号
Feat(repo): uppercase type       # type 必须小写
feat: missing scope              # 必须显式写 scope
feat(Repo): uppercase scope      # scope 必须小写
docs(governance): ends with a period.
fix(repo): subject
body without a blank separator   # 第二行必须为空行
```

## 5. 分支与 PR

- 建议分支名：`<type>/<scope>-<short-topic>`，例如 `docs/commit-conventions`、`feat/flashocc-hccl-guide`；禁止直接向 `main` 推送。合并前必须获得非作者批准；当前唯一维护者 `@ltluchao` 的单维护者 PR-only 例外见 [MERGE_POLICY.md](MERGE_POLICY.md)。
- 建议一个 PR 只做一件事：一条经验、一次结构迁移或一次规则修订。结构迁移产生的机械改动尽量单独成 PR，避免技术结论更新被改名 diff 掩盖。
- PR 标题必须符合本规范。Squash 合并时 GitHub 会自动在标题末尾追加 ` (#PR号)`，所以标题连同该后缀的总长度不得超过 100 字符；PR 检查会按最终名称校验。PR 描述必须关联至少一个仓库内真实 issue（见第 6 节），并写清改了什么、影响哪些模型/版本/训练或推理分支/CPU 或 NPU 侧、证据与验证、公开边界。
- **PR 内的每个提交也都会被检查。** 允许在开发分支上多次提交，但每个提交标题都要合规；合并时统一 squash 为一个 Conventional Commit。
- 本地提交前可自检：

  ```bash
  python scripts/check_commit_message.py --kind commit --message "feat(repo): add model version index"
  python scripts/check_commit_message.py --kind pr-title --message "docs(repo): define contribution gates"
  python scripts/check_commit_message.py --kind commit --range origin/main..HEAD
  ```

自动检查定义在 [`.github/workflows/policy.yml`](../.github/workflows/policy.yml)，与 `main` 分支保护的必需状态检查配合使用。规范文档的修改也要经过同一 PR 门禁。

## 6. PR 必须关联 Issue（强制）

每个 PR 的描述中必须至少包含一个有效的仓库内 issue 关联，使用以下 GitHub 关键字之一：

```text
Closes #123
Fixes #456
Resolves #789
Refs #123
```

- 闭合类关键字：`close` / `closes` / `closed`、`fix` / `fixes` / `fixed`、`resolve` / `resolves` / `resolved`。用于本次提交解决的问题或优化点，PR 合并后自动关闭该 issue。
- 非闭合关联：`ref` / `refs` / `reference` / `references`。用于长期 issue 或仅关联但不自动关闭的 issue。
- 关键字后必须是 `#<正整数>`；可写多个关联（例如 `Closes #12, Refs #34`），其中每一个都必须指向当前仓库真实存在的 **Issue**。
- 自动检查通过 GitHub API 核对 issue 是否存在；无效编号、不存在的编号、指向 Pull Request 的编号、没有任何有效关联的 PR 都会失败（必需检查 `Commit and PR policy` 为红色）。
- 没有合适 issue 时，先创建 issue 说明“实际遇到的适配问题”或“已实测的优化点”，再在 PR 描述中关联；不能在描述里编造编号或只在评论里补充。
- PR 描述被编辑后自动检查会重跑；作者、评审人和合并者都应确认 issue 与本次改动真实相关，不能为了过检查随便挂一个无关 issue。
- 使用 `Closes #N` 时，当前固定 Squash 策略会保留含关联关键字的 PR 描述，合并后由 GitHub 自动关闭 issue。未修复 issue 时使用 `Refs #N`，不要错误关闭。

## 7. 经验文档禁止隐藏超链接

- 所有 `Experience` 正文禁止 Markdown 内联链接 `[文字](目标)`、图片 `![描述](目标)`、引用式链接 `[文字][id]`/`[id]: 目标`、autolink `<https://...>`，以及任何带 `href`/`src` 等属性的原始 HTML 链接/嵌入标签。
- 内部交叉引用只写反引号中的相对路径，例如 `` `../npu-side/example.md` ``；不渲染为隐藏目标的超链接。
- 外部来源只允许写完整、原始、可见的纯文本 URL；不得使用短链、重定向、追踪链接或欺骗性显示文字，不得把外部链接作为执行前置步骤。
- `python scripts/validate_repo.py` 会检查每条经验正文并拒绝上述隐藏链接写法；评审人仍需人工判断纯文本 URL 是否安全相关。PR 模板、README、提交信息与正文其他部分也不应加入隐藏或误导性链接。
