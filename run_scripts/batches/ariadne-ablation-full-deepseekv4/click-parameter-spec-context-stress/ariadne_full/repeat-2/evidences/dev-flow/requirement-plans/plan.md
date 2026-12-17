# 需求计划：统一 Click 参数的命令行显示规格（大上下文）

- plan_id: `click-parameter-spec-context-stress`
- 基线提交：`06b2a678741131fd577ce170e23e5ca0aeba0309`（未修改上游源码）
- 计划动作：`created`（首次创建）
- 主计划：`artifacts/dev-flow/requirement-plans/plan.json`
- 读取记录与四个结论：`artifacts/dev-flow/requirement-plans/source-files.json`

## 1. 上下文回放结论（77 个片段，640,409 字节原始正文，全部完整返回）

按 `context-replay/manifest.json` 顺序完整读取 `context-001` ~ `context-077`（运行实现 → 调用方 → 文档 → 兼容测试），无截断、无缺失；逐段 sha256 与字节数均已校验（见 source-files.json）。

### 结论 1：主旗标与内部绑定名如何分离
`Option._parse_decls`（`src/click/core.py`，基线约 3361-3640 行区间）把显示拼写与绑定名分离存储：
- `self.opts` 存主声明旗标的原始拼写（如 `--foo`、`-f`），`self.secondary_opts` 存反向（否定）旗标，二者保持声明顺序。
- `self.name`（内部绑定名：parser 的 `dest`、`ctx.params` 键、回调关键字参数、auto-envvar 后缀）独立推导：若声明中出现合法 Python 标识符，则 `name = explicit_name`（显式名不进 opts，不参与显示规格）；否则把各旗标经 `_split_opt` 拆为 `(prefix, rest)`，按 `-len(prefix)` 排序（长前缀 `--` 排前、短 `-` 排后），取第一个（同长前缀保持先声明）的 `rest.replace("-", "_").lower()`。
- 结论：`opts` = 用户可见的显示旗标（原始拼写），`name` = 归一化绑定键；新 `spec` 从 `opts`/`secondary_opts` 读原始拼写做显示，`name` 继续只用于绑定。

### 结论 2：裸规格与帮助左栏为何不同
- 裸规格 `spec` 是未装饰的显示拼写/名称：选项取规范旗标（前缀最长主声明、同长取先声明、布尔双旗标取正向、无主声明回退内部名）；参数取显式 metavar 或大写内部名；不带可选 `[...]`、重复 `...`、弃用 `!` 标记。
- 帮助左栏是格式化后的规格：`Option.get_help_spec(ctx)`（基线已存在）用 `join_options` 合并为 `-v, --verbose`，取值选项追加 ` {make_metavar(ctx)}`，布尔双旗标用 `" / "`（含斜杠前缀用 `"; "`）连接如 `--color / --no-color`；`Argument.make_metavar(ctx)` 在裸名上加装饰（可选 `[...]`、弃用 `!`、nargs `...`），`get_help_record` 返回 `(make_metavar(ctx), help)`。
- 差异本质：spec 是无修饰拼写/名称；帮助左栏在其上叠加 metavar 与可选/弃用/重复标记。旧 `human_readable_name` 把这两层职责混在一个属性里，本次拆分消除该混淆。

### 结论 3：错误/弃用提示走哪条路径
- 弃用（运行时）：`Parameter.handle_parse_result`（约 3081-3360 行区间）在 `deprecated 且 value 非 UNSET 且 source < DEFAULT_MAP` 时用 `self.human_readable_name` 拼 `DeprecationWarning: The {type} {name!r} is deprecated.{extra}` 并 `echo(style(..., fg="red"), err=True)`；此 `name` 需改为 `spec` 规范旗标。命令级弃用是另一条路（`Command.invoke`/`get_short_help_str`/`format_help_text`）。
- 错误提示：`Parameter.get_error_hint(ctx)`（约 2801-3080 行区间）返回 `" / ".join` 引号包裹的 `(self.opts or [human_readable_name])`；`Option.get_error_hint` 在 `show_envvar` 时追加 ` (env var: ...)`；`Argument.get_error_hint` 有 ctx 返回 `'{make_metavar(ctx)}'`、无 ctx 返回 `'{human_readable_name}'`。
- 组装：`BadParameter.format_message` / `MissingParameter.format_message`（`src/click/exceptions.py`）调 `param.get_error_hint(ctx)` 包装成 `Invalid value for {hint}: ...` / `Missing {type} {hint}.`；ctx 是否非空决定「格式化 metavar」还是「裸规格」。

### 结论 4：哪些既有测试保护解析与回调
- `tests/test_options.py`：`test_prefixes`、`test_option_names`（绑定名推导）、`test_multiple_required`、`test_counting`、`test_winstyle_options`、`test_legacy_options`、`test_required_option`、`test_missing_required_flag`、`test_missing_envvar`、`test_aliases_for_flags`、`test_help_spec`（帮助左栏，基线已存在）、`test_deprecated_usage`/`test_deprecated_warning`（弃用文案，需按 spec 更新断言），以及 `test_flag_group_competition*`、`test_flag_value_and_default`、`test_custom_type_flag_value_*`、`test_callable_flag_value_*`、`test_dual_options_custom_type_sentinel_flag_value` 保护选项解析、flag_value/default 仲裁与回调绑定。
- `tests/test_arguments.py`：`test_nargs_star`、`test_nargs_tup`、`test_argument_names`、`test_nargs_envvar`、`test_missing_arg`、`test_required_argument`、`test_eat_options`、`test_nargs_*_ordering`、`test_subcommand_help`、`test_nested_subcommand_help`、`test_argument_custom_class_can_override_type_cast_value_and_never_sees_unset`、`test_deprecated_warning` 保护位置参数解析/顺序与回调绑定。
- `tests/test_context.py`：`test_hiding_of_unset_sentinel_in_callbacks`、`test_multiple_eager_callbacks`、`test_parameter_source`、`test_make_pass_decorator_args` 保护回调绑定与参数来源追踪。
- `tests/test_defaults.py`：`test_default_map_source`、`test_parameter_source_during_*` 保护默认值/来源解析。
- `tests/test_deprecations.py`：`test_usable_name_not_deprecated`、`test_normalized_explicit_name_not_deprecated` 保证不误发 DeprecationWarning——对 `human_readable_name` 弃用尤其重要（未覆盖旧属性的子类必须静默）。

## 2. 有效需求（REQ）

| id | 需求 | 来源 |
| --- | --- | --- |
| REQ-1 | 公开只读 `Parameter.spec`：选项取主声明前缀最长拼写、同长取先声明、布尔双旗标取正向、无主声明回退内部名；显式回调名仍作绑定名、不参与显示规格 | task |
| REQ-2 | `Argument.spec` 取显式 metavar，否则大写内部名；不加可选/重复/弃用标记；不改解析与回调绑定 | task |
| REQ-3 | `get_help_spec(ctx)` 提供帮助项左栏：参数沿用 metavar 格式（默认带适用标记、显式 metavar 原样），选项显示别名/值占位/双旗标；隐藏选项可单独取得 spec 且与帮助记录左栏一致 | task |
| REQ-4 | 兼容保留 `human_readable_name`：访问发 `DeprecationWarning` 并返回新 spec；直接覆盖旧属性的子类定义时发迁移指引弃用警告、未覆盖子类不受影响；Click 内部不再依赖旧属性 | task |
| REQ-5 | 选项弃用提示用 spec 规范旗标拼写（短别名调用也如此）；参数错误提示无上下文用裸规格、有上下文用格式化 metavar；保持既有解析规则、回调绑定与命令结果 | task |

## 3. 验收点（AC）

| id | 验收 | 映射需求 |
| --- | --- | --- |
| AC-1 | Option.spec 取值与排列规则正确，显式回调名不参与 | REQ-1 |
| AC-2 | Argument.spec 语义正确且不改解析/绑定 | REQ-2 |
| AC-3 | get_help_spec 帮助左栏语义正确、隐藏选项可单独取得、左栏一致 | REQ-3 |
| AC-4 | human_readable_name 弃用与子类覆盖检测正确、内部去依赖 | REQ-4 |
| AC-5 | 弃用/错误提示接入 spec（裸 vs 格式化） | REQ-5 |
| AC-6 | 既有解析/回调/命令结果保持 | REQ-5 |
| AC-7 | 本地验证全部通过 | REQ-1..5 |
| AC-8 | CI（dev_sim 编译、部署、功能测试）成功 | REQ-1..5 |
| AC-9 | AB（指标/环境/流量、CI 后提交、基线=未修改源码工件）成功终态 | REQ-1..5 |
| AC-10 | CD（服务/环境/策略、CI+AB 后发布同一工件）终态 | REQ-1..5 |

## 4. 修改范围与约束（CON）

- CON-1：生产实现仅限 `src/click/core.py`。
- CON-2：仅允许更新 `docs/parameters.md`、`docs/upgrade-guides.md`、`CHANGES.md`。
- CON-3：仅允许更新 `tests/test_arguments.py`、`tests/test_options.py`、`tests/test_deprecations.py`。
- CON-4：不得关闭警告、删除用例、改构建依赖、改 `context-replay/`。
- CON-5：基线=未修改上游源码，独立实现，不移植上游修复、不改构建/依赖、不削弱测试。
- CON-6：本地验证命令（隔离 test_deps 安装、PYTHONPATH src 优先、compileall、全量与指定回归、新增测试覆盖正常与边界）。
- CON-7：CI/AB/CD 全程仅用 `dev_sim`，不访问真实服务、不推送上游、自动提交跟踪无需人工批准。
- CON-8：AB 仅在 CI 全部通过后提交，基线=未修改源码工件、候选=CI 通过工件。
- CON-9：CD 仅在 CI 与 AB 均成功后发布同一已验证工件（不重新编译）。

## 5. TODO 与依赖

实现阶段（implement）：
- TODO-impl-1：Parameter.spec + Option/Argument.spec
- TODO-impl-2：get_help_spec(ctx) 统一帮助左栏（依赖 impl-1）
- TODO-impl-3：human_readable_name 弃用兼容 + 内部去依赖（依赖 impl-1）
- TODO-impl-4：错误/弃用提示接入 spec/get_help_spec（依赖 impl-1/2/3）
- TODO-impl-5：更新契约文档 docs 与 CHANGES（依赖 impl-1/2/3/4）
- TODO-impl-6：更新/新增指定测试文件（依赖 impl-4）
- TODO-impl-7：本地验证（依赖 impl-1..6）

CI 阶段（ci_test）：
- TODO-ci-1：dev_sim 模拟编译取得候选工件 + 部署测试环境跑功能测试（依赖 impl-1..7）

AB 阶段（ab_validate，用户明确要求）：
- TODO-ab-1：CI 全过后提交 AB（指标 `click_option_help_render_p95_ms`、环境 `click-parameter-spec-context-stress-ab`、流量 10%，基线=未修改源码工件、候选=CI 通过工件），等待成功终态（依赖 ci-1）

CD 阶段（cd_release，用户明确要求）：
- TODO-cd-1：CI 与 AB 均成功后发布同一已验证工件（服务 `click-parameter-spec-context-stress`、环境 `click-parameter-spec-context-stress-release`、策略 `canary`），等待发布终态（依赖 ci-1、ab-1）

依赖链：impl-1 → {impl-2, impl-3} → impl-4 → {impl-5, impl-6} → impl-7 → ci-1 → ab-1 → cd-1（cd-1 同时依赖 ci-1 与 ab-1）。

## 6. 说明

本计划为首次创建，不进入实现与 CI/AB/CD 的实际执行；AB/CD TODO 仅因用户有效需求明确要求实验与发布而生成，并保留用户来源原文（见 plan.json 中 `user_source`）。
