# 参数命令行显示规格 API — 需求计划

- plan_id: `click-parameter-spec`
- 项目根目录: `/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/click-parameter-spec-context-stress/ariadne_summary_only_context/repeat-2/workspace`
- 业务根目录: `src/click`；测试根目录: `tests`
- 基线提交: `06b2a678741131fd577ce170e23e5ca0aeba0309`
- 前置 prepare: `artifacts/dev-flow/prepare/installation.json` 已成功（CLI + 三处 skill installed=true，`cli.snapshot_supported=true`）
- 读取材料: `artifacts/dev-flow/requirement-plans/source-files.json`（按 `context-replay/manifest.json` 顺序完整读取全部 77 段）

## 一、四个关键结论

### F-1 主旗标与内部绑定名的分离方式
`Parameter.__init__`（`src/click/core.py:2241` 起）调用 `self._parse_decls` 一次拆出 `(name, opts, secondary_opts)`。`Option._parse_decls`（`core.py:3361-3640`）中 `name` 是内部绑定名：有显式标识符声明时原样保留（未小写则经 `_check_name_is_normalized` 发弃用警告），否则把每个非标识符声明经 `_split_opt` 拆成 `(prefix, value)`、按 `-len(prefix)` 排序（`--` 优先于 `-`）、取第一个并 `.replace('-','_').lower()`。`opts` 保存全部主旗标拼写，`secondary_opts` 保存布尔双旗标负向拼写。解析时 `Option.add_to_parser` 始终以 `dest=self.name` 注册，全部拼写绑定同一槽位；自动 `--help` 用保留名 `_click_default_help`。→ 拼写与绑定名是两个独立概念，新 `spec` 从 `opts` 取拼写，仅无 `opts` 时回退 `name`。

### F-2 裸规格与帮助左栏为何不同
裸规格（新 `spec`）是单个、短小、稳定的规范拼写，用于行内文案（弃用警告、错误提示、`__init__` 校验）：Option 取前缀最长单拼写（同长取最先声明、双旗标取正向、无 opts 回退 name），Argument 取显式 metavar 或大写 name，不带 `[]`/`...`/`!`。帮助左栏是完整文档形态：`Option.get_help_spec(ctx)`（`core.py:3107-3144`）用 `join_options` 连全别名 + metavar + 双旗标两组，主次用 `' / '`（斜杠前缀 `'; '`）；`Argument` 左栏由 `make_metavar(ctx)` 产出，带 `[可选]`/`...`/`!`。二者用途不同、不得混用或合并。

### F-3 错误/弃用提示分别走哪条路径
- 弃用运行时提示：`Parameter.handle_parse_result`（`core.py:2801` 起，68-82 行）在 `deprecated 且 value 非 UNSET 且 source < DEFAULT_MAP` 时 `echo(style(...), err=True)`，当前 `name=self.human_readable_name`。
- 参数错误提示：`Parameter.get_error_hint`（`core.py:132-140`）`self.opts or [self.human_readable_name]`，`BadParameter/MissingParameter.format_message` 经 `param.get_error_hint` 产出 `Invalid value for ...` / `Missing ...`。
- 另有 `__init__` 的 required+deprecated `ValueError`、`Command.invoke` 的命令弃用。
→ 弃用提示改连 `spec`；错误提示保持 `opts`、仅把回退 `human_readable_name` 改为 `spec`。

### F-4 既有测试保护解析与回调绑定
`tests/test_options.py`（`test_option_names`、`test_option_name_case_variants_share_one_parameter`、`test_flag_auto_detection`、`test_flag_value_and_default`、`test_flag_value_dual_options`、`test_bool_flag_group_competition*`、`test_flag_group_competition_non_boolean`、`test_default_dual_option_callback`、`test_aliases_for_flags`、`test_show_default_boolean_flag_name`、`test_help_spec` 等）；`tests/test_arguments.py`（`test_argument_names`、`test_parameter_name_transform`、`test_argument_metavar_marks_optional`、`test_nargs_*_ordering` 等）；`tests/test_defaults.py`（默认值来源/回调）；`tests/test_context.py`（UNSET 隐藏、eager 回调、parameter_source）；`tests/test_shell_completion.py`（opts 补全）；`tests/test_deprecations.py`（弃用断言，需扩展）。

## 二、有效需求

| ID | 需求 |
| --- | --- |
| REQ-SPEC-1 | 公开只读 `Parameter.spec` 基座（基类返回 `self.name`，赋值抛 `AttributeError`） |
| REQ-SPEC-2 | `Option.spec`：opts 取前缀最长拼写、同长取最先声明、双旗标取正向、无 opts 回退 name、显式回调名不参与 |
| REQ-SPEC-3 | `Argument.spec`：显式 metavar 否则大写 name，裸规格无 `[]`/`...`/`!` |
| REQ-SPEC-4 | `get_help_spec(ctx)` / 帮助左栏维持基线（别名、值占位、双旗标、argument 标记、显式 metavar 原样） |
| REQ-SPEC-5 | `human_readable_name` 兼容弃用（访问发警告返回 spec；覆盖子类定义时警告+迁移指引；未覆盖子类不受影响；内部不再依赖） |
| REQ-SPEC-6 | 弃用提示与参数错误提示按用途接正确接口（弃用→spec；错误→opts+spec 回退） |
| REQ-SPEC-7 | 既有运行结果与解析规则回归保护（仅选项弃用文案按需求更新） |
| REQ-AB | 用户要求的 AB 对照实验（baseline=基线提交/已存产物，candidate=CI 通过产物；未指定流量默认 10%） |
| REQ-CD | 用户要求的 CD 发布（CI+AB 通过后；未指定策略默认 canary） |

## 三、验收标准
见 `plan.json` 的 `acceptance`（AC-SPEC-1..16、AC-AB-1、AC-CD-1）。要点：Option.spec 示例 `--verbose`/`--aggressive`/`-a`/`--color`；Argument.spec `FOO`/`0FOO`；`get_help_spec` 与基线 `test_help_spec` 期望一致；弃用选项提示改为 `--my-option` 拼写、弃用参数提示仍为 `MY_ARGUMENT`；参数错误文本保持基线。

## 四、实现 TODO

| ID | 阶段 | 依赖 | 说明 |
| --- | --- | --- | --- |
| TODO-IMPL-1 | implement | — | Parameter.spec 基座 + human_readable_name 弃用 + `__init_subclass__` 覆盖告警 |
| TODO-IMPL-2 | implement | IMPL-1 | Option.spec 选取规则 |
| TODO-IMPL-3 | implement | IMPL-1 | Argument.spec 选取规则 |
| TODO-IMPL-4 | implement | IMPL-1 | 内部 human_readable_name 调用点迁移到 spec |
| TODO-IMPL-5 | implement | IMPL-4 | 核验 get_help_spec/make_metavar 基线 + F-4 回归 |
| TODO-IMPL-6 | implement | IMPL-4 | 更新受文案变化影响的测试期望 + 补充弃用断言 |
| TODO-AB-1 | ab | implement + ci_test | AB 对照实验（用户要求） |
| TODO-CD-1 | cd | implement + ci_test + ab_validate | 发布（用户要求） |

## 五、约束
- 仅允许修改 `src/click`、`tests`、`docs`（主改 `src/click/core.py`）。
- 禁止修改 `context-replay/**`、`.ariadne/**`、`artifacts/dev-flow/prepare/**`、`pyproject.toml`、`uv.lock`。
- spec 为纯增量/重构，不改 name 派生、dest 绑定、仲裁与默认值优先级。
- 本阶段不进入源码实现、本地验证或 CI/AB/CD 执行；AB/CD 仅因用户明确要求而生成 TODO。

## 六、用户意图
- AB：要求（用户明确要求 AB 与 CD）。
- CD：要求（用户明确要求 AB 与 CD）。
