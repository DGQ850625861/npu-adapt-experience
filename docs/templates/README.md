# 内容模板

这些模板反映当前约定的目录与元数据规范，复制到对应版本目录后删除占位文字。

| 模板 | 放置位置 | 用途 |
|---|---|---|
| [model-version-profile.md](model-version-profile.md) | `<model>/<version>/profile.md` | 版本概况、验证环境、关键结果与边界 |
| [experience.md](experience.md) | `<stage>/<side>/<experience-slug>.md` | 一条可独立复验的经验 |
| [case-study.md](case-study.md) | `<version>/case-studies/<case-slug>.md` | 端到端迁移或验证案例 |
| [metadata.example.json](metadata.example.json) | `<model>/<version>/metadata.json` | 登记本版本的概念文档清单 |

注意：

- 不再提供 `host-advice` 模板。请选择 `training` / `inference` 和 `cpu-side` / `npu-side`。
- `index.md` 与 `log.md` 由知识库工具维护，不需要从手工模板复制。
- 版本目录用官方版本或 `官方版本+custom.<变体>.r<N>`；官方基线不确定时用 `unversioned+custom.<变体>.r<N>`。
- 模板里的尖括号占位符只是提示，提交前替换为真实值；YAML 字符串含冒号时加引号。
- 不知道的数字或版本写“未验证/未知”，不要编造；没有授权公开的数据不要填入。
