# click 参数命令行显示规格 API（spec）——需求与执行计划

- plan_id: `click-parameter-spec-api`
- 业务根目录：`.`（click 库仓库，版本 `8.6.0.dev0`）
- 前置：`artifacts/dev-flow/prepare/installation.json` 已成功（CLI 与三处 skill `installed=true`，`cli.snapshot_supported=true`）。
- 计划性质：首次创建（`plan_action=created`）。

## 有效需求（摘要）

1. `Parameter.spec`：参数在命令行上的单个主旗标拼写（含前缀）。前缀最长优先（`--` 优于 `-` 优于 `/`、`+`）；同长取先声明；布尔双旗标取正向（`opts` 一侧，永不取 `secondary_opts` 的否定侧）；无主声明回退内部绑定名 `self.name`。不依赖 ctx。
2. `Argument.spec`：显式 `metavar` 否则 `self.name.upper()`。
3. `get_help_spec(ctx)`：帮助记录左栏统一接口。`Option.get_help_spec` 保留；新增 `Argument.get_help_spec(ctx)` 返回 `make_metavar(ctx)`；`get_help_record` 左栏由 `get_help_spec` 派生。
4. `human_readable_name`：访问发 `DeprecationWarning`（stacklevel 指向 click 之外），保留旧返回值（Option/Parameter 返回 `name`，Argument 返回 `metavar`/大写名）；内部不再访问。
5. 按用途接线：帮助→`get_help_spec`；错误→`get_error_hint`（`opts` 全拼写，空回退 `[spec]`；Argument 无 ctx 用 `spec`）；弃用→`handle_parse_result` 与 `__init__` 的 ValueError 用 `spec`。
6. 用户明确要求 CI、AB、CD。

## 分析结论（来自 context-replay 77 段，共 640,409 字节）

1. **主旗标与内部绑定名如何分离**：`Option._parse_decls`（`src/click/core.py`）返回三元组 `(name, opts, secondary_opts)`。`opts`/`secondary_opts` 是用户输入的命令行旗标（`--foo` 等），`name` 是解析器 `dest` 与回调入参的绑定名。`add_to_parser` 以 `opts` 传 `const=True`、`secondary_opts` 传 `const=False`，并把 `dest=self.name` 交给 `_OptionParser`——旗标负责“识别”，内部名负责“存储”。名字推导本身就用“前缀最长（`possible_names.sort(key=lambda x: -len(x[0]))`）、稳定序取先声明”的规则，`spec` 复用同一选择语义但保留带前缀的旗标拼写。
2. **裸规格与帮助左栏为何不同**：裸规格（`spec`）是**单个**主旗标拼写（如 `--verbose`），用于错误/弃用提示里指出“哪个参数”；帮助左栏（`get_help_spec(ctx)`）列出**全部**拼写加 metavar（如 `-v, --verbose TEXT`、`--color / --no-color`），服务于帮助页 definition list 的 term 列。二者用途不同，不能互相替代。
3. **错误/弃用提示走哪条路径**：错误提示经 `Parameter.get_error_hint`（`self.opts or [self.human_readable_name]`，被 `BadParameter.format_message`/`MissingParameter.format_message` 消费）与 `Argument.get_error_hint`（有 ctx 用 `make_metavar`、无 ctx 用 `human_readable_name`）。弃用提示经 `Parameter.handle_parse_result`（`echo(style(...))`，取 `self.human_readable_name`）以及 `Parameter.__init__` 的“deprecated 且 required” `ValueError`（同样取 `human_readable_name`）。命令级弃用在 `Command.invoke`（用 `self.name`，不在此范围）。
4. **哪些既有测试保护解析与回调**：`tests/test_options.py` 的 `test_help_spec`、`test_option_names`、`test_flag_auto_detection`、`test_flag_value_and_default`、`test_flag_group_competition*`、`test_missing_*`、`test_counting`、`test_aliases_for_flags` 等；`tests/test_arguments.py` 的 `test_argument_names`、`test_argument_metavar_*`、`test_missing_arg`、`test_nargs_*`、`test_argument_help_*`；`tests/test_deprecations.py`；`tests/test_formatting.py`；`tests/test_shell_completion.py`；`tests/test_defaults.py`；`tests/test_context.py`。这些必须继续全绿。唯一需要随需求更新的既有断言是 `tests/test_options.py::test_deprecated_warning`（`option 'my_option' is deprecated` → `option '--my-option' is deprecated`），因为弃用提示改用 `spec`（选项的 spec 是带前缀的主旗标）。

## 范围与受保护路径

- 允许改源码：仅 `src/click/core.py`。
- 允许改测试：`tests/`（新增/更新 `test_options.py`、`test_arguments.py`、`test_deprecations.py` 等）。
- 禁止修改：其余 `src/click/*`（parser/decorators/types/exceptions/formatting/shell_completion/testing/globals/_utils/__init__/termui/utils/_compat/_textwrap/_termui_impl/_winconsole）、`docs/`、`examples/`、`pyproject.toml`、`uv.lock`、`README.md`、`CHANGES.md`、`.github/`、`.pre-commit-config.yaml`。
- 已知构建/测试：`pytest`（`[tool.pytest.ini_options] filterwarnings=["error"]`，`addopts=-m 'not stress'`，`testpaths=["tests"]`）。task 未给 UT 覆盖率阈值，CI 阶段报告真实覆盖率、不编造阈值。

## 用户要求与 AB/CD 来源

用户 task 明确要求 CI、AB、CD，因此本计划生成 `TODO-7`（ci_test）、`TODO-8`（ab_validate）、`TODO-9`（cd_release）。AB 的 metric/env/流量与 CD 的 service/env/strategy 由相应 Node 按 task 或 CLI 默认（流量 10%、策略 canary）解析，本计划不伪造具体值。
