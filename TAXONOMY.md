# 知识分类与目录规范

本文件定义 `models/` 下的稳定结构、版本命名、归属判断和元数据字段。规则服务于检索与复验，不追求把每个问题都塞进一个格子。

## 1. 定位顺序

```text
模型 → 版本 → 训练 / 推理 → CPU 侧 / NPU 侧
```

- **模型**：稳定的模型族或项目标识，例如 `flashocc`。同一模型族的不同版本放在同一目录下。
- **版本**：可唯一标识模型基线的目录名。优先使用官方发布版本；定制模型使用第 2 节的派生版本号。
- **阶段**：只取 `training` 或 `inference`。
- **侧**：只取 `cpu-side` 或 `npu-side`，表示经验的主要落点，不表示只有这一侧受影响。

## 2. 版本标识

### 2.1 官方版本

直接使用官方发布的版本号或 tag；目录名使用小写 ASCII，保留官方原始写法到元数据。

- 官方版本为 `v1.2.0` → 目录 `v1.2.0/`。
- 官方版本为 `FlashOCCV2` → 目录 `flashoccv2/`，元数据中的 `upstream_version` 仍写 `FlashOCCV2`。
- 官方没有给出可用版本号时，不用仓库提交日期、论文日期或自造 `v0.1` 代替。

### 2.2 定制派生版本

定制模型使用：

```text
<官方基线>+custom.<变体>.r<N>
```

- `<官方基线>` 是已确认的官方版本目录名。
- `custom` 明示这是派生基线，不是官方发布。
- `<变体>` 使用小写 ASCII、数字、点、下划线或连字符描述已脱敏的变体，例如 `fisheye`；不得写客户名、内部项目代号或其他受限信息。
- `r<N>` 是正整数修订号，从 `r1` 开始；仅当权重、结构、输入输出或关键预处理等**模型基线发生变化**时递增。只补文档、修链接或更新验证证据，不改变版本目录。
- 不能把 CANN、PyTorch、torch_npu、驱动版本或硬件型号拼进模型版本。

示例：

```text
flashoccv2+custom.fisheye.r1
flashoccv2+custom.fisheye.r2
v1.2.0+custom.lora.r1
```

只有确认该定制模型基于对应官方基线时才能使用官方前缀。若无法确认官方基线：

```text
unversioned+custom.<变体>.r<N>
```

例如 `unversioned+custom.fisheye.r1`。此时元数据必须记录 `upstream_version: null` 和 `base_verified: false`；不得把“参考了某官方模型的思路”写成“基于官方某版本”。

目录名中的 `+` 是定制派生版本的保留分隔符，一个目录名最多出现一次。官方版本若本身含特殊字符，以原文保存在元数据，目录名使用经维护者确认的规范化标识。

## 3. 目录布局

```text
models/
├── index.md
├── log.md
└── <model-slug>/
    ├── index.md
    └── <version-slug>/
        ├── index.md
        ├── profile.md
        ├── metadata.json
        ├── training/
        │   ├── index.md
        │   ├── cpu-side/
        │   │   ├── index.md
        │   │   └── <experience-slug>.md
        │   └── npu-side/
        │       ├── index.md
        │       └── <experience-slug>.md
        ├── inference/
        │   ├── index.md
        │   ├── cpu-side/
        │   │   ├── index.md
        │   │   └── <experience-slug>.md
        │   └── npu-side/
        │       ├── index.md
        │       └── <experience-slug>.md
        └── case-studies/
            ├── index.md
            ├── <case-slug>.md
            └── assets/
```

- `index.md` 和 `log.md` 由知识库工具生成，通常不手工编辑。
- 一个具体经验是一篇概念文档，**直接放入** `training` 或 `inference` 下的某一侧目录，不再加 `experiences` 中间层。
- **没有 `host-advice` 类型或目录。** 原先可能按 host 汇总的建议拆分到具体经验：建议本身是关于哪一阶段、哪一侧的问题，就写到哪里。
- `profile.md` 是版本级概况，`case-studies/` 是版本级共享的端到端案例。案例可引用多个叶子经验，不重复搬移其技术结论。
- 一个跨侧问题只设一个**主侧**；另一侧的影响通过正文链接或案例关联，避免双份维护。

## 4. 四个叶子怎么选

| 叶子 | 主要判断对象 | 典型问题 |
|---|---|---|
| `training/cpu-side` | 训练进程的宿主机/控制与数据供给 | DataLoader、内存、NFS 与数据路径、启动入口、模板参数校验、HCCL 控制面与拓扑选择 |
| `training/npu-side` | 训练中的设备执行与数值 | 自定义算子/autograd、dtype 转换、HBM、HCCL 数据面、反向与损失尺度 |
| `inference/cpu-side` | 推理/评估的数据与口径 | 权重和样本清单、GT 固定、预处理/后处理、评测脚本与汇总口径 |
| `inference/npu-side` | 推理/评估中的设备执行 | NPU 算子路径、dtype/allocator、分布式评估集合通信、数值与性能偏差 |

判断步骤：

1. 问题是否只在模型基线、权重或输入/输出契约变化时需要重新记录？如果是，属于该版本。
2. 问题发生在训练还是推理/评估？放在对应的 `training` / `inference`。
3. 直接执行点或主要根因在宿主机控制/数据/启动路径，还是在设备执行/算子/通信数据面？据此选择 `cpu-side` / `npu-side`。
4. 错误栈最先出现在哪侧不等于根因在哪侧；写清误判与最终主侧的依据。

## 5. 文档类型

| 类型 | 位置 | 作用 |
|---|---|---|
| `Model Version Profile` | `<version>/profile.md` | 版本概况、验证环境、关键结果、已知边界、文档导航 |
| `Experience` | `<stage>/<side>/<slug>.md` | 一条可独立定位与复用的经验：现象、排查、根因、修复、验证、边界 |
| `Case Study` | `<version>/case-studies/<slug>.md` | 端到端迁移/验证案例，串联多条经验和证据，保存损失/精度/性能图 |

不单设 `Host Advice`。通用背景或某个宿主机上的总结，如果值得保留，改写为对应阶段/侧的具体可复验经验，或者放在版本 profile 的验证环境与边界中。

## 6. 元数据约定

每个版本目录有 `metadata.json`，机器可读地列出该版本的全部概念与可选验证摘要。字段建议：

```json
{
  "schema_version": 1,
  "status": "draft",
  "model": {
    "slug": "flashocc",
    "name": "FlashOCC"
  },
  "version": {
    "slug": "unversioned+custom.fisheye.r1",
    "display": "unversioned+custom.fisheye.r1",
    "official_release": false,
    "upstream_version": null,
    "custom_suffix": "custom.fisheye.r1",
    "base_verified": false,
    "version_note": "归档未提供可确认的官方基线；不得描述为官方 FlashOCC 发布版本。"
  },
  "profile": "profile.md",
  "documents": {
    "training": {
      "cpu-side": [],
      "npu-side": []
    },
    "inference": {
      "cpu-side": [],
      "npu-side": []
    },
    "case_studies": []
  }
}
```

约定：

- 数组里是相对**版本目录**的文件路径，例如 `training/npu-side/hccl-allreduce-kdouble-ce-loss-cast-float32.md`。
- 列出的文件必须存在且有 OKF 必备 frontmatter；`profile.md` 不得出现在叶子数组中。
- 版本目录名必须等于 `version.slug`。
- `official_release: true` 时 `custom_suffix: null`、`upstream_version` 为官方原始版本；`official_release: false` 时必须有 `custom_suffix`，并且 `upstream_version` 与 `base_verified` 必须诚实一致。
- `status` 描述版本知识成熟度；每条经验有自己的证据状态，不得因为列入 metadata 就当作已验证。
- 元数据只描述公开可复验信息，不包含客户、真实主机、账号、路径或凭据。

## 7. 一份可发布经验的最低质量线

1. 标题与摘要可被搜索，摘要说清“什么场景的什么问题”。
2. 给出模型、版本、阶段、侧、问题域、状态和 `verified_stack`。
3. 现象保留关键报错，但已按 [docs/EVIDENCE.md](docs/EVIDENCE.md) 脱敏。
4. 分开写事实、假设、排除了什么、根因证据和实际修复。
5. 有可复验步骤或判据；没有独立验证的内容明确标记，不能写成已验证。
6. 所有相对链接与文件路径可解析；更新 metadata、OKF `index.md` 与追加式 `log.md`。
7. 定制版本遵守第 2 节，不用自造官方版本、不把思路来源冒充代码基线。

## 8. 演进规则

- 新增官方版本：新建对应版本目录，不影响旧版本。
- 新增定制版本：确认官方基线后使用带后缀的新版本目录；基线变化才升 `rN`。
- 移动/重命名：通过单独的结构 PR 完成，更新所有入链和 metadata。
- 过时版本：不删除证据，在 profile/经验中标记 `deprecated` 或 `superseded` 并链接替代版本。
