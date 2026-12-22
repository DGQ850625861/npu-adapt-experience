# Changelog

本文件记录公开仓库面向贡献者与读者的重要变化。格式参考 Keep a Changelog；版本号属于项目文档/仓库，不是模型版本号。

## [Unreleased]

### Added

- 根目录 `README.md`，说明项目定位、四类叶子、版本命名、证据要求与当前状态。
- `TAXONOMY.md`：`模型 → 版本 → 训练/推理 → CPU 侧/NPU 侧` 目录规范；官方版本与 `官方版本+custom.<变体>.r<N>` 定制派生版本；无官方基线时使用 `unversioned+custom.<变体>.r<N>`。
- `CONTRIBUTING.md`、`ROADMAP.md`、`docs/EVIDENCE.md` 与 `docs/PROVENANCE.md`，以及项目 README/NOTICE 许可元数据。
- 许可证、行为准则、安全文档与仓库编辑器配置。

### Changed

- 仓库归属由个人账号迁移至 GitHub Organization [`npu-adapt`](https://github.com/npu-adapt)，地址改为 [npu-adapt/npu-adapt-experience](https://github.com/npu-adapt/npu-adapt-experience)。
- README 与分类规则明确取消 `host-advice`：按阶段和 CPU/NPU 侧直接归类，版本信息不混入框架或 CANN 版本。
- `main` ruleset 的 bypass list 仅保留用户 `@ltluchao`，模式 `For pull requests only`；自动合并保持关闭。

### Planned

- 发布首批 FlashOCC 鱼眼定制案例与四条路径下的适配经验；具体版本目录待官方基线确认，不预填虚构版本。
- 上线完整内容校验器、OKF 索引/日志一致性检查和必需内容检查。

## Governance history

- `docs(governance): add repository gates and commit conventions` — Policy 工作流、提交检查器与单元测试。
- `docs(governance): define branch protection and merge policy` — 合并策略与提交约定。
- `docs(governance): document solo-maintainer PR-only exception (#4)` — 同步单维护者 PR-only 例外。
