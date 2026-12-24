---
type: Experience
kind: fix
id: efficientsam3/unversioned+custom.evm-dctrl.r1/atlas-900-a3-ascend-910c/training/cpu-side/pythonpath-precedes-tbe-import-error-500001
title: PYTHONPATH 旧路径遮蔽正式依赖，tbe 导入报内部错误 500001
summary: 训练环境 PYTHONPATH 残留旧版框架路径，优先于正式安装路径被导入，torch_npu 初始化阶段报内部错误 500001；清理 PYTHONPATH 后恢复
model: efficientsam3
version: unversioned+custom.evm-dctrl.r1
target: atlas-900-a3-ascend-910c
stage: training
side: cpu-side
category: environment
status: verified
tags: [training, environment, pythonpath, tbe, import-error]
stack_npu: Atlas 900 A3 SuperPoD / Ascend 910C
stack_os: unknown
stack_python: unknown
stack_cann: 8.5.0
stack_driver: unknown
stack_torch: 2.7.1
stack_torch_npu: 2.7.1.post11
stack_framework: unknown
updated: 2026-12-24
---

## Context

- 场景：EfficientSAM3 定制变体训练启动前的环境准备。宿机/容器内 PYTHONPATH 为历史遗留配置，指向旧版组件路径。
- 触发条件：启动训练脚本，torch_npu 初始化阶段失败，日志报内部错误码 500001；可搜索关键字：500001、tbe、PYTHONPATH、torch_npa import error、内部错误 500001、te/tbe 导入失败。
- 观察到的异常：同版本 torch_npu 在干净环境可正常导入，仅在带旧 PYTHONPATH 的环境必现，故障点在 CANN 工具链（te/tbe）导入阶段。

## Analysis

- 根因：PYTHONPATH 中的旧路径在 sys.path 中优先于 site-packages，tbe/te 相关模块解析到旧版本组件，与当前 CANN 8.5.0 运行时的期望不匹配，触发内部错误 500001。
- 判定方法：在 Python 中打印 sys.path 与 tbe 模块的实际加载路径（module file），确认加载来源是 PYTHONPATH 旧路径而非正式安装路径。
- 已排除假设：CANN 环境变量未生效（环境回显正常）；torch_npu 安装损坏（干净环境复验正常）；版本组合不支持（同组合其他节点正常）。

## Change

- 最小修复为环境层：清理训练入口脚本中的 PYTHONPATH 遗留条目，使 tbe/te 解析回正式安装路径；不修改任何代码。
- 预防措施写入迁移清单：训练启动前用 module 打印法检查关键组件（tbe、te、torch_npu）实际加载路径；环境变量注入收敛到统一模板，禁止临时追加。
- 取舍：不动 CANN/torch_npu 安装，不改 sys.path 注入逻辑，避免影响其他依赖 PYTHONPATH 的作业。

## Verification

- 对照：同一节点同一命令，清理 PYTHONPATH 前后对比；清理前稳定复现 500001，清理后启动正常，多 epoch 训练无环境类报错。
- 结果：问题在全部训练节点按同一方式处理后消失；判定方法（模块加载路径打印）沉淀为环境检查步骤。
- 证据级别：原始贡献者实测（报错日志与清理前后启动记录）。

## Limits

- 500001 是 CANN 内部错误码，触发场景不止本条（包括倒错的环境、损坏的算子包等）；本条只覆盖“PYTHONPATH 遮蔽”这一成因，遇到同码应先做模块加载路径排查。
- 容器与宿机共享挂载 PYTHONPATH 的场景（如继承宿机 profile）同样适用本判定方法。
- 回滚：恢复原 PYTHONPATH 即回滚；无代码与数据变更。
