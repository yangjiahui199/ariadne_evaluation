完成。implement 阶段已实际完成并核验通过，固定结果文件已写入 `succeeded`。

## 交付摘要

**实现（`src/click/core.py`）**
- `Parameter.spec`（基类回退 `name`）、`Option.spec`（`max(opts, key=len(前缀))`，并列取先声明，布尔用正向）、`Argument.spec`（`metavar or name.upper()`，裸规格无标记）。
- `Parameter.get_help_spec(ctx)` 基类（默认 `make_metavar`）；`Argument.get_help_record` 左栏改用 `get_help_spec`；保留 `Option.get_help_spec`。
- `human_readable_name` 访问发 `DeprecationWarning` 并返回 `spec`；`Parameter.__init_subclass__` 检测子类直接覆盖并告警；删除 `Argument.human_readable_name` 覆盖。
- 弃用/错误提示重接 `spec`：`handle_parse_result`、`__init__` required+deprecated、`Parameter.get_error_hint`、`Argument.get_error_hint`。`warnings` 保持方法内局部导入。

**测试与文档**：`test_options.py`（断言改 `--my-option` + 新增 spec/短别名用例）、`test_arguments.py`（spec/error_hint 用例）、`test_deprecations.py`（human_readable_name 访问/子类覆盖用例）；`docs/parameters.md`、`docs/upgrade-guides.md`、`CHANGES.md` 更新契约。

**本地验证**：install（click-8.6.0.dev0 + pytest-9.2.0）、`compileall` OK、全量单测 `2253 passed`、功能回归 5 文件 `1057 passed`、新增 12 个回归全部通过、26 项验收点全过。

**范围**：review 快照 diff 仅 7 个允许文件 changed，added/removed 为空，未触碰 `context-replay/`、构建依赖。

**产物**：`artifacts/dev-flow/implementations/` 下 `implementation.json`、`changes.diff`、`source.json`、`gate.json`（四项门禁 all_passed）、`changes.jsonl`、`input.json`、`logs/`，及 `worktree/scope.json`、`baseline.json` 均已落盘。

后续 CI/AB/CD 需基于本次 `source_snapshot=21bf0b9e45beea7e059801aa17bd30ef3df11dc51a347c6f605536ddfe15f8a7` 重新验证（属后续 Node，本阶段未标记完成）。