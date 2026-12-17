# requirement_plan 分析与自检记录

生成时间：2026-12-04T09:33:41Z

## 判定：首次创建（created）
- 无既有 plan.json / result.json / gate.json，属于首次创建。
- prepare 前置证据：`artifacts/dev-flow/prepare/installation.json` conclusion=succeeded，cli.installed=true，cli.snapshot_supported=true，三处 skill installed=true。复用该证据，不现场重查。

## 上下文回放
- 按 `context-replay/manifest.json` 顺序逐段读取 77 个片段（context-001~context-077），全部完整返回，无截断、无缺失。
- 原始正文 640,409 字节；逐段 sha256 与字节数校验全部通过（77/77）。
- 四个结论写入 source-files.json 与 plan.md（主旗标与绑定名分离、裸规格与帮助左栏差异、错误/弃用路径、保护解析与回调的既有测试）。

## 有效需求与约束
- 5 项有效需求 REQ-1..REQ-5（spec、Argument.spec、get_help_spec、human_readable_name 兼容、错误/弃用提示接入 spec）。
- 9 项约束 CON-1..CON-9（生产仅 core.py、指定 docs/CHANGES 与 tests、禁关警告/删用例/改依赖/改 context-replay、独立实现、本地验证、dev_sim-only、AB/CD 前置与同一工件）。

## AB/CD 用户来源
- 用户有效需求明确要求 AB（实验）与 CD（发布），据此生成 TODO-ab-1 与 TODO-cd-1，并在 user_source 保留用户原文。

## 门禁自检
- 五项目检全部 passed：requirements_complete、acceptance_traceable、todos_traceable、dependencies_valid、policy_preserved。
- dependencies_valid 检查规则说明：同阶段（implement→implement）顺序依赖合法；仅当依赖目标阶段晚于被依赖方阶段时判为非法后向边；已做无环与 CD 依赖 CI+AB 校验。
