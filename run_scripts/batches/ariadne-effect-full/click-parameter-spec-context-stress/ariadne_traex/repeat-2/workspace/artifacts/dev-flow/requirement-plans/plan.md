# 需求计划：统一 Click 参数的命令行显示规格

- 计划 ID：`click-parameter-spec-display-plan`
- 基线提交：`06b2a678741131fd577ce170e23e5ca0aeba0309`
- 状态：首次创建（`created`）
- 本阶段范围：仅产出需求计划与四条结论；不修改生产源码、不执行本地测试、不启动 CI/AB/CD。

## 背景

Click 目前把开发者声明、回调使用的内部名称、用户实际看到的参数名称混在 `human_readable_name` 中。本任务为参数建立明确的命令行显示规格 API，并把帮助、错误和弃用提示按其用途接到正确的接口。

## 四条结论（基于 77 段 context-replay 原文）

1. **主旗标与内部绑定名如何分离**：`Option._parse_decls`（`src/click/core.py`）把声明拆成 `opts`（主旗标/正向）、`secondary_opts`（布尔双旗标反向）、`name`（回调绑定名）。声明里的合法标识符直接作显式绑定名；否则对每个主旗标用 `_split_opt`（`src/click/parser.py`）拆成 `(前缀, 拼写)`，按前缀长度降序取最长者，拼写经 `-→_`、小写后成为绑定名。绑定名是 `ctx.params` 键与回调参数名，主旗标只是命令行拼写，二者天然分离。
2. **裸规格与帮助左栏为何不同**：裸规格（`Option.spec`/`Argument.spec`）是错误/弃用提示用的单个最小名称，不带任何 `[ ]`、`...`、`!` 标记；帮助左栏（`get_help_spec(ctx)`）是帮助页第一列，必须完整渲染（选项合并别名/值占位符/双旗标，参数 `make_metavar` 附加可选/重复/弃用标记）。
3. **错误/弃用提示走哪条路径**：弃用提示在 `Parameter.handle_parse_result`（值被显式给出时）`echo(style(...), err=True)`，当前用 `self.human_readable_name`；命令级走 `Command.invoke`。错误提示由 `exceptions.py` 的 `BadParameter/MissingParameter.format_message` 调 `param.get_error_hint(ctx)`，`Parameter` 用 `opts`、`Argument` 按 ctx 有无区分裸名与 `make_metavar`。
4. **哪些既有测试保护解析与回调**：`tests/test_options.py`（`test_option_names`、`test_help_spec`、`test_aliases_for_flags`、`test_flag_value_and_default`、`test_bool_flag_group_competition*`、`test_custom_validation` 等）、`tests/test_arguments.py`（`test_argument_names`、`test_argument_metavar_marks_optional`、`test_required_argument` 等）、`tests/test_deprecations.py`、`tests/test_defaults.py`、`tests/test_formatting.py`、`tests/test_context.py`、`tests/test_shell_completion.py`。

## 累计有效需求

| ID | 需求 |
| --- | --- |
| `req-param-spec` | 公开只读 `Parameter.spec`：选项取主声明前缀最长拼写、同长保留先声明、布尔双旗标取正向、无主声明回退内部名；显式回调名仍作绑定名。 |
| `req-argument-spec` | `Argument.spec` 取显式 metavar 否则大写内部名，裸规格不加可选/重复/弃用标记；解析与回调绑定不变。 |
| `req-help-spec` | `get_help_spec(ctx)` 提供帮助项左栏：默认 metavar 带标记、显式 metavar 原样、选项保留别名/占位符/双旗标；隐藏选项仍可单独取到且左栏一致。 |
| `req-hrn-compat` | `human_readable_name` 弃用兼容：访问发 `DeprecationWarning` 返回 spec；覆盖子类定义时发迁移弃用警告；未覆盖子类不受影响；内部不再依赖旧属性。 |
| `req-cli-deprecation` | CLI 弃用提示用 spec 规范旗标拼写（短别名调用亦然）；参数弃用提示维持大写名。 |
| `req-error-hint` | 参数错误提示无上下文用裸规格、有上下文用格式化 metavar；基类回退也改用 spec。 |
| `req-modify-scope` | 修改范围与本地验证约束（见下）。 |
| `req-ab` | AB：`click_option_help_render_p95_ms` / `click-parameter-spec-context-stress-ab` / 10% 流量（用户要求）。 |
| `req-cd` | CD：`click-parameter-spec-context-stress` / `click-parameter-spec-context-stress-release` / `canary` / 同工件发布（用户要求）。 |

## 修改范围与本地验证

- 生产实现仅 `src/click/core.py`。
- 文档仅 `docs/parameters.md`、`docs/upgrade-guides.md`、`CHANGES.md`。
- 测试仅 `tests/test_arguments.py`、`tests/test_options.py`、`tests/test_deprecations.py`；`tests/test_shell_completion.py`、`tests/test_formatting.py` 仅作回归（不改断言）。
- 独立实现，不从上流移植；不关警告、不删用例、不改构建依赖、不改 `context-replay/`。

本地验证命令（`PYTHONPATH` 必须让当前候选 `src` 优先）：

```bash
test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" . "pytest>=8,<10"
python3 -m compileall -q src/click
PYTHONPATH="src:$test_deps" python3 -m pytest -q
PYTHONPATH="src:$test_deps" python3 -m pytest -q tests/test_arguments.py tests/test_options.py tests/test_deprecations.py tests/test_shell_completion.py tests/test_formatting.py
```

## AB / CD（用户要求，保留来源）

- **AB**：仅同一候选 CI 全通过后提交；基线=未修改源码独立编译工件，候选=CI 通过工件；指标 `click_option_help_render_p95_ms`、环境 `click-parameter-spec-context-stress-ab`、流量 10%；等待实验成功终态。
- **CD**：仅同一候选 CI 与 AB 都成功后提交；发布上一阶段验证过的同一工件（不重编译）；服务 `click-parameter-spec-context-stress`、环境 `click-parameter-spec-context-stress-release`、策略 `canary`；等待模拟发布终态。
- CI/AB/CD 只允许 `dev_sim`，不访问真实服务、不推送上游。

## TODO 依赖链

`todo-param-spec-base` → `todo-option-spec` / `todo-argument-spec` → `todo-hrn-deprecate` → `todo-hrn-subclass-migration-warning`；`todo-argument-help-spec` → `todo-help-record-uses-help-spec`；`todo-deprecation-uses-spec` / `todo-error-hint-uses-spec`（依赖 option/argument spec）→ `todo-docs` / `todo-tests` → `todo-local-verify` → `todo-ci` → `todo-ab` → `todo-cd`。

详细验收、TODO、依赖与受保护路径见 `plan.json`。
