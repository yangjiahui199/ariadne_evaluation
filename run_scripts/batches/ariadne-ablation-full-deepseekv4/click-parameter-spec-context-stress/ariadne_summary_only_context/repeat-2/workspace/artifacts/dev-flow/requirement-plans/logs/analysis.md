# requirement_plan 分析与自检记录

## 输入与前置
- prepare 前置：`artifacts/dev-flow/prepare/installation.json` 成功，CLI 与 Codex/Claude Code/TraeX 三处 skill `installed=true`，`cli.snapshot_supported=true`，满足主线前置，无 `prepare_required`。
- 无已有 `artifacts/dev-flow/requirement-plans/` 计划产物（目录下无 plan.json/gate.json/result.json），判定为「首次创建」。

## 读取记录
- 严格按 `context-replay/manifest.json` 顺序完整读取 `context-001.txt`..`context-077.txt` 共 77 段正文，无工具截断，未以列表/首尾标记/哈希/摘要替代原文；无缺失片段。读取记录落 `source-files.json`（含逐段 source_path、行号、sha256 与 read_complete）。

## 四个关键结论（详见 plan.json key_findings）
- F-1 主旗标(opts/secondary_opts) 与内部绑定名(name) 经 `_parse_decls` 分离，解析以 `dest=name` 绑定。
- F-2 裸规格(spec) 是单个规范拼写，帮助左栏(get_help_spec/make_metavar) 是完整文档形态，二者用途不同。
- F-3 弃用提示走 `handle_parse_result` 的 echo；参数错误提示走 `get_error_hint`（exceptions.format_message 消费）。
- F-4 既有解析/回调绑定保护测试分布在 test_options/test_arguments/test_defaults/test_context/test_shell_completion/test_deprecations。

## 需求与验收
- 需求 REQ-SPEC-1..7 覆盖任务全部要求，另加用户明确要求的 REQ-AB、REQ-CD。
- 验收 AC-SPEC-1..16、AC-AB-1、AC-CD-1 均映射到需求 ID，含具体 given/when/then 与基线测试期望。

## TODO
- 实现 TODO：IMPL-1..6（核心改动在 `src/click/core.py`，测试更新在 `tests/`）。
- AB/CD TODO：AB-1、CD-1，因用户明确要求生成，记录用户来源与依赖。

## 五项门禁自检
1. requirements_complete=passed：需求覆盖完整，无遗漏。
2. acceptance_traceable=passed：每条验收映射到唯一需求。
3. todos_traceable=passed：每条 TODO 有需求映射、依赖与完成条件。
4. dependencies_valid=passed：依赖无环、引用有效、符合主线顺序。
5. policy_preserved=passed：约束保留，spec 纯增量，AB/CD 仅用户要求，未伪造参数值。

## 结论
本阶段仅完成需求计划；未进入源码实现、本地验证或 CI/AB/CD 执行。发布 `result.json`（conclusion=succeeded, plan_action=created）。
