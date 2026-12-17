# context-replay 读取记录与四条源码结论

## 读取记录

按 `context-replay/manifest.json` 顺序完整读取全部 77 个片段（context-001 到 context-077），
原始正文合计 640,409 字节。每段一次 Read 完整返回，无截断、无缺失。
（`artifacts/dev-flow/requirement-plans/source-files.json` 与 `plan.json` 的 SC-1..SC-4 与本结论一致。）

## 结论一：主旗标与内部绑定名如何分离

`Option._parse_decls`（baseline core.py 约 2780-2863）遍历 `param_decls`：
- 合法标识符声明记为 `explicit_name`，直接成为 `self.name`（保留原拼写，非小写显式名另发迁移弃用警告）；
- 非标识符声明按 `/`（前缀为 `/` 时按 `;`）拆成主声明 `opts` 与次级声明 `secondary_opts`；
- 无显式名时 `possible_names` 按前缀长度降序排序（`key=-len(x[0])`，稳定排序使同长保留最先声明），
  取首个去掉前缀、`-` 换 `_`、小写后作为 `self.name`。

因此内部绑定名源自前缀最长的主声明拼写，`opts`/`secondary_opts` 保留原始旗标显示拼写；
显式回调名只进入 `self.name`，不进入 `opts`，不参与显示规格选择。

## 结论二：裸规格与帮助左栏为何不同

- 裸规格 `spec` 是单个规范拼写：选项取主声明中一个旗标（前缀最长、同长取最先、布尔双旗标取正向、
  无主声明回退内部名），参数是显式 metavar 或大写内部名，不带 `[可选]`/`...`/`!` 标记。
- 帮助左栏 `get_help_spec(ctx)` 是完整标注渲染：选项用 `join_options` 合并全部别名（按前缀长度排序、
  `, ` 连接）、附加值占位符 `make_metavar`、双旗标用 ` / `（或 `; `）连接；参数用 `make_metavar(ctx)`
  保留 `[可选]`（非 required 加方括号）、`nargs!=1` 加 `...`、`deprecated` 加 `!`。

二者用途不同：前者是消息里引用的规范标识，后者是帮助页左栏的完整渲染。

## 结论三：错误/弃用提示走哪条路径

- 弃用提示在 `Parameter.handle_parse_result`（baseline 约 2917-2973）：`deprecated` 且值来自
  COMMANDLINE/ENVIRONMENT 时格式化 `DeprecationWarning: The {param_type} {name!r} is deprecated.{extra}`
  并 echo 到 stderr；当前 `name` 取自 `self.human_readable_name`（改为 `self.spec`）。
- 参数错误提示走 exceptions：`BadParameter.format_message` 与 `MissingParameter.format_message`
  在 `self.param` 存在时调用 `param.get_error_hint(self.ctx)`。
- `Parameter.get_error_hint` 用 `self.opts`（或 `[human_readable_name]` 回退）以 ` / ` 连接；
  `Option.get_error_hint` 追加 env var 后缀；`Argument.get_error_hint` 有 ctx 时用 `make_metavar(ctx)`、
  无 ctx 时用 `human_readable_name`。
- 接线目标：回退改 `self.spec`；`Argument.get_error_hint` 无上下文用裸 `spec`、有上下文用格式化 metavar。

## 结论四：哪些既有测试保护解析与回调

- `tests/test_options.py`：`test_option_names`、`test_flag_auto_detection`、`test_flag_value_and_default`、
  `test_default_dual_option_callback`、`test_bool_flag_group_competition*`、
  `test_flag_group_competition_non_boolean` / `_repeated_cmdline` / `_four_flags`、
  `test_bool_flag_group_parameter_source`、`test_counting`、`test_option_with_optional_value`、
  `test_multiple_option_with_optional_value`、`test_aliases_for_flags`、
  `test_dual_options_custom_type_sentinel_flag_value`、`test_custom_validation`、
  `test_callback_validates_prompt`、`test_option_custom_class_can_override_type_cast_value_and_never_sees_unset`、
  `test_help_spec`、`test_deprecated_warning`（需更新断言）、`test_deprecated_required`。
- `tests/test_arguments.py`：`test_nargs_*`、`test_argument_names`、`test_required_argument`、
  `test_argument_metavar_marks_optional`、`test_argument_get_help_record_never_none`、
  `test_argument_custom_class_can_override_type_cast_value_and_never_sees_unset`。
- `tests/test_defaults.py`：`test_parameter_source_*`、`test_shared_param_prefers_first_default`。
- `tests/test_shell_completion.py`：选项/参数名补全。
- `tests/test_context.py`：`test_multiple_eager_callbacks`、`test_hiding_of_unset_sentinel_in_callbacks`。
- `tests/test_deprecations.py`：名称弃用警告契约。

spec 改动不得触碰 `self.name`/`opts`/`secondary_opts`/`_parse_decls`/parser 桥接，这些测试保持通过。
