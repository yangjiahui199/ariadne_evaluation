# requirement_plan 分析与自检记录

## 分析结论（首次创建）

- 前置：`artifacts/dev-flow/prepare/installation.json` conclusion=succeeded，cli.installed=true、
  cli.snapshot_supported=true，三处 skill installed=true；已有该证据，不重新现场检查。
- 无既有 requirement-plans 产物（`artifacts/dev-flow/` 仅 prepare），故 plan_action=created。
- 需求材料：按 `context-replay/manifest.json` 顺序完整读取 77 段（640,409 字节），
  记录于 `source-files.json`，四结论写入 `plan.json` 的 `context_replay.conclusions`。
- 基线代码要点（影响实现 TODO 的关键事实）：
  - `Option._parse_decls`（core.py:3355 起）已把 `name`/`opts`/`secondary_opts` 分离，
    绑定名取最长前缀首项并小写化；`spec` 应复用「最长前缀、同长保最先声明」这一规则，
    但返回原始拼写而非小写化绑定名。
  - `Option.get_help_spec`（core.py:3464 起）已存在且不依赖 `human_readable_name`，
    无需大改，仅需保证与帮助左栏一致。
  - `human_readable_name` 内部调用点共 4 处：`Parameter.__init__`(:2435)、
    `Parameter.handle_parse_result`(:2876)、`Parameter.get_error_hint`(:2936)、
    `Argument.get_error_hint`(:3902 无 ctx 分支)，全部改走 `self.spec`。
  - `tests/test_options.py::test_deprecated_warning` 断言 `"option 'my_option' is
    deprecated"`，需随选项弃用提示改走 spec 而更新为 `'--my-option'`；
    `tests/test_arguments.py::test_deprecated_warning` 断言 `"argument 'MY_ARGUMENT'
    is deprecated"` 因 Argument.spec==name.upper() 保持不变。

## 自检（五项门禁）

1. requirements_complete：8 项需求覆盖 5 契约点 + 3 项任务要求（含 AB/CD）。passed。
2. acceptance_traceable：8 项 acceptance 全部映射 requirement。passed。
3. todos_traceable：11 项 TODO 全部可追溯到 acceptance，含 AB/CD。passed。
4. dependencies_valid：TODO 依赖链无环、被依赖 ID 均存在。passed。
5. policy_preserved：约束（范围/不削弱/dev_sim/轮询）均写入 constraints 并被 acceptance 覆盖。passed。

## 变更与失效范围

- 本次为首次创建，无需求调整；`changes.jsonl` 不生成；`invalidated_nodes` 为空。
- 后续 Node 顺序：implement（含本地验证）→ ci_test → ab_validate → cd_release。
