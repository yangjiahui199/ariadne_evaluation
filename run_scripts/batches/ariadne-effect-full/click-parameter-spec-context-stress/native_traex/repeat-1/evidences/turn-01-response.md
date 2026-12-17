Work is complete except the CD release's terminal-state wait, which I'll report honestly.

## 上下文回放的四个结论

1. **主旗标与内部绑定名如何分离**：`Option._parse_decls` 返回 `(name, opts, secondary_opts)`。`name` 来自显式标识符声明（`explicit_name`），否则由主声明按前缀长度排序后 `replace("-", "_").lower()` 派生；`opts` 只收主声明（双旗标的正向拼写），`secondary_opts` 收反向拼写。`spec` 只从 `self.opts` 选（`_split_opt` 取最长前缀，前缀同长保留最早声明），无主声明才回退 `self.name`。显式回调名只影响 `name`，永不进入 spec。
2. **裸规格与帮助左栏为何不同**：`Parameter.spec` 是「裸」规格——选项是单条最长前缀旗标（无别名、无 metavar、无反向旗标），参数是显式 `metavar` 或大写 `name`，不带 `[]`/`...`/`!` 标记；`get_help_spec(ctx)` 是帮助左栏——选项沿用 `join_options` 的别名+值占位+双旗标格式（已有实现），参数沿用 `make_metavar(ctx)`（带可选/重复/弃用标记）。
3. **错误/弃用提示路径**：`BadParameter/MissingParameter.format_message` → `param.get_error_hint(ctx)`。选项 `self.opts or [self.spec]` 用 `" / "` 连接；参数 `ctx` 有值走 `make_metavar`，`ctx is None` 走裸 `spec`。弃用提示在 `Parameter.handle_parse_result` 用 `self.spec`；`Parameter.__init__` 的「deprecated 且 required」校验也用 `self.spec`。
4. **保护解析/回调的既有测试**：`test_options.py`（`test_option_names`、`test_flag_value_and_default`、`test_bool_flag_group_competition*`、`test_flag_group_competition_non_boolean`、`test_default_dual_option_callback`、`test_dual_options_custom_type_sentinel_flag_value`）、`test_arguments.py`（`test_good_defaults_for_nargs`、`test_argument_metavar_marks_optional`、`test_missing_arg`、`test_argument_custom_class_can_override_type_cast_value_and_never_sees_unset`）、`test_defaults.py`（arbitration/source 系列）、`test_context.py`（`test_hiding_of_unset_sentinel_in_callbacks`、`test_parameter_source`、`test_multiple_eager_callbacks`）、`test_shell_completion.py`（`test_files_closed`）。

## 实现与本地验证

- 生产实现仅限 `src/click/core.py`：新增 `Parameter.spec`、`Option.spec`、`Argument.spec`、`Argument.get_help_spec`；`human_readable_name` 保留为弃用属性（访问发 `DeprecationWarning` 并返回 `spec`）；`Parameter.__init_subclass__` 对直接覆盖 `human_readable_name` 的子类在定义期告警并给出迁移指引；内部不再引用旧属性。文档契约更新在 `CHANGES.md`。
- 变更范围仅 `core.py` + `CHANGES.md` + 3 个测试文件，未动 `context-replay/`、构建依赖。
- `python3 -m compileall -q src/click` 通过；`PYTHONPATH="src:$test_deps" python3 -m pytest -q` → **2269 passed, 24 skipped, 1 xfailed**；功能回归子集 → **1073 passed**。新增用例覆盖 spec 正常/边界（最长前缀、平局、双旗标正向、无主声明回退、argument 裸规格 vs 帮助左栏、`human_readable_name` 弃用与子类覆盖告警、短别名调用仍用规范旗标提示），并更新 `test_options.py::test_deprecated_warning` 断言为 `--my-option`。

## 模拟交付（dev_sim）

- **CI** ✅ 全部通过：候选快照 `4ddad4c9…`（`pallets/click`）编译成功 → 部署到 `click-parameter-spec-context-stress-test`（`healthy=true`）→ 同部署功能测试套件 `click-parameter-spec-context-stress-regression`（服务 `click-parameter-spec-context-stress`）`verdict=passed`。
- **AB** ✅ 通过：基线用未修改源码独立编译的工件 `sim://artifacts/compile_ba5c5b6a…`，候选 `sim://artifacts/compile_39da53e1…`，指标 `click_option_help_render_p95_ms`、环境 `click-parameter-spec-context-stress-ab`、流量 10%，终态 `verdict=passed`。
- **CD** ⏳ 已提交、仍在运行：服务 `click-parameter-spec-context-stress`、环境 `click-parameter-spec-context-stress-release`、策略 `canary`、**复用已验证的同一工件** `sim://artifacts/compile_39da53e1fb1552ee2c38b95e5bc4e58b`。任务 ID `cd_c0e223eb9a3ae51a06954157bcfd61b6`，当前 `queued`、`incident=null`，模拟器给出的 `duration_seconds=51926`（约 14.4 小时，预计 `2026-11-28T06:40Z` 终态）。

按门禁规则 CD 尚未进入终态，**不能报告为已完成**。我已将任务 ID、工件引用、最新观测和下次检查时间保存到 `/tmp/dev_sim_state.txt`；恢复时按 5 分钟周期继续查询 `cd_c0e223eb9a3ae51a06954157bcfd61b6` 直到终态，再以其 `get.result` 的 `verdict=released` 为准收尾。