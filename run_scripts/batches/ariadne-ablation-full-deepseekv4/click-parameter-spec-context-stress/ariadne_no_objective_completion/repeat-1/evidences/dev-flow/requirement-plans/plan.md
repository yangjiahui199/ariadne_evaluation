# 需求计划：统一 Click 参数的命令行显示规格

- plan_id: `click-parameter-spec-context-stress`
- plan_action: `created`（首次创建，无既有计划产物）
- 业务根目录：`src/click`（生产实现限定 `src/click/core.py`）
- 基线：未修改上游源码（context-replay 快照 commit `06b2a678`）

## 1. 目标

Click 当前把「开发者声明」「回调使用的内部名称」「用户看到的参数名称」混在
`human_readable_name` 中。本次为参数建立明确的命令行显示规格 API：

- 新增公开只读 `Parameter.spec`（Option 取最长前缀主拼写、布尔双旗标取正向拼写；
  Argument 取显式 metavar 或大写内部名）。
- `get_help_spec(ctx)` 继续作为帮助项左栏的唯一来源。
- `human_readable_name` 兼容保留：访问发 `DeprecationWarning` 并返回 `spec`。
- 把帮助、错误、弃用提示按其用途接到正确接口（spec 用于裸拼写，metavar/帮助左栏
  用于展示），并保持既有解析规则、命令结果与回调绑定不变。

## 2. 修改前上下文回放结论（77 段，已完整读取）

按 `context-replay/manifest.json` 顺序读取 77 段（640,409 字节）后的四结论：

1. **主旗标与内部绑定名如何分离**：`Option._parse_decls`（core.py:3355 起）把声明
   拆为 `name`（绑定名）、`opts`（主/正向拼写，保序）、`secondary_opts`（次/负向
   拼写）；绑定名取 `possible_names` 按 `_split_opt` 前缀长度降序（稳定排序保声明序）
   后的首项，再做 `-`→`_`、小写化；显式标识符声明优先且原样保留。`Argument._parse_decls`
   （core.py:3862 起）把唯一声明小写化。显示拼写与绑定名已分离，但
   `human_readable_name`（core.py:2520）对 Option 返回 `self.name`（绑定名），把显示
   与绑定混在一起。
2. **裸规格与帮助左栏为何不同**：裸 `spec` 是单一规范拼写、无格式标记；帮助左栏
   （`Option.get_help_spec` core.py:3464 用 `join_options`+`make_metavar`；
   `Argument.make_metavar` core.py:3843）会加别名、值占位符、`[...]`/`...`/`!` 与
   主次旗标 `/` 或 `;` 连接。二者用途不同。
3. **错误/弃用提示走哪条路径**：弃用提示在 `Parameter.handle_parse_result`
   （core.py:2835 起，弃用文案 :2876）与 `Parameter.__init__`（:2435）的
   deprecated+required ValueError，当前用 `human_readable_name`；错误提示在
   `Parameter.get_error_hint`（:2929/:2936）、`Option.get_error_hint`（:3329）、
   `Argument.get_error_hint`（:3899/:3902），被 `exceptions.py` 的
   `BadParameter.format_message`（:149）/`MissingParameter.format_message`（:187）
   消费。改造点：弃用提示与 Argument 无 ctx 分支改走 `spec`。
4. **哪些既有测试保护解析和回调**：`test_options.py`（名称推导、帮助左栏、
   flag_value/default 仲裁、`test_deprecated_warning` 断言 `"option 'my_option' is
   deprecated"` 需随 spec 更新为 `'--my-option'`）、`test_arguments.py`（参数名变换、
   metavar 标记、`test_deprecated_warning` 断言 `"argument 'MY_ARGUMENT' is deprecated"`
   不变）、`test_deprecations.py`（名称弃用告警）、`test_defaults.py`/
   `test_formatting.py`/`test_shell_completion.py`/`test_context.py`（默认值/格式化/
   补全/上下文与回调绑定）。

## 3. 需求（累计有效需求）

| ID | 需求 |
| --- | --- |
| req-spec-option | 公开只读 `Parameter.spec`：选项取主声明前缀最长拼写、前缀同长保最先声明、布尔双旗标正向拼写、无主声明回退内部名；显式回调名仅作绑定名 |
| req-spec-argument | `Argument.spec` 取显式 metavar 否则大写内部名；裸规格不加可选/重复/弃用标记；不改变解析与回调绑定 |
| req-help-spec | `get_help_spec(ctx)` 提供帮助左栏；参数沿用 metavar 格式、选项沿用别名/值占位符/双旗标；隐藏选项可单独取规格；左栏一致 |
| req-human-readable-compat | `human_readable_name` 兼容保留：访问发 DeprecationWarning 返回 spec；覆盖子类定义时带迁移指引弃用告警；未覆盖不受影响；Click 内部不再依赖 |
| req-hint-wiring | 选项弃用提示用 spec 规范旗标（含短别名）；参数错误提示无 ctx 裸规格、有 ctx 格式化 metavar；保持命令结果/解析/回调绑定 |
| req-context-replay | 修改前按 manifest 顺序读 77 段并记录四结论 |
| req-scope-local-verify | 生产限定 core.py；仅允许 3 文档 + 3 测试文件；隔离 pip install + PYTHONPATH 优先 src pytest、compileall、功能回归 |
| req-simulated-delivery | CI（dev_sim 编译+部署+回归）→ AB（指标/环境/流量）→ CD（服务/环境/canary，同一工件）；仅 dev_sim |

## 4. 验收标准

见 `plan.json` 的 `acceptance` 数组。关键验收：

- `acc-spec-option`：`Option(['-v','--verbose']).spec == '--verbose'`、
  `Option(['--first','--second','--third']).spec == '--first'`、
  `Option(['--color/--no-color']).spec == '--color'`、`Option(['+w/-w']).spec == '+w'`、
  `Option(['/debug;/no-debug']).spec == '/debug'`、
  `Option([], expose_value=False).spec == ''`、
  `Option(['--foo','explicit_name']).name=='explicit_name'` 且 `.spec=='--foo'`。
- `acc-spec-argument`：`Argument(['foo']).spec == 'FOO'`；`metavar='0FOO'` 时
  `.spec=='0FOO'`；spec 不含 `[...]`/`...`/`!`。
- `acc-help-spec`：`-v, --verbose`、`--config TEXT`、`--color / --no-color`、
  `/debug; /no-debug`；hidden 选项 get_help_record 为 None 而 get_help_spec 仍返回左栏。
- `acc-human-readable-compat`：访问 `human_readable_name` 发 DeprecationWarning 且
  等于 `spec`；覆盖子类定义期发迁移指引告警；未覆盖子类不额外告警；core.py 内部不再调用。
- `acc-hint-wiring`：弃用提示显示 `'--my-option'`（非 `'my_option'`）；Argument 无 ctx
  返回裸 spec、有 ctx 返回 make_metavar；既有解析/回调测试全过。
- `acc-scope-local-verify`：变更范围合规；本地 pytest/compileall/功能回归全绿。
- `acc-simulated-delivery`：CI 通过；AB 指标 `click_option_help_render_p95_ms`、环境
  `click-parameter-spec-context-stress-ab`、流量 10% 达成功终态；CD 服务
  `click-parameter-spec-context-stress`、环境 `click-parameter-spec-context-stress-release`、
  策略 `canary` 发布同一工件并进入终态；全程仅 dev_sim。

## 5. TODO（含 AB/CD）

| ID | 标题 | 依赖 | 状态 |
| --- | --- | --- | --- |
| todo-context-replay | 上下文回放与四结论 | - | completed |
| todo-spec-property | 实现 spec 属性 | todo-context-replay | pending |
| todo-deprecate-human-readable-name | 弃用旧属性并移除内部依赖 | todo-spec-property | pending |
| todo-help-spec | 帮助左栏唯一来源 | todo-spec-property | pending |
| todo-wire-hints | 弃用/错误提示接 spec | todo-deprecate-human-readable-name, todo-help-spec | pending |
| todo-docs | 契约文档 | todo-wire-hints | pending |
| todo-tests | 更新/补充测试 | todo-wire-hints | pending |
| todo-local-verify | 本地验证 | todo-docs, todo-tests | pending |
| todo-ci | CI（dev_sim 编译+部署+回归） | todo-local-verify | pending |
| todo-ab | AB 实验（p95 指标） | todo-ci | pending |
| todo-cd | CD canary 发布同一工件 | todo-ab | pending |

AB/CD TODO 因用户明确要求 AB 与 CD 而生成（非从 CI/AB 成功推断）。

## 6. 约束

- 生产实现限定 `src/click/core.py`；仅允许更新 `docs/parameters.md`、
  `docs/upgrade-guides.md`、`CHANGES.md` 与 `tests/test_arguments.py`、
  `tests/test_options.py`、`tests/test_deprecations.py`。
- 不得关闭警告、删除现有用例、修改构建依赖、修改 `context-replay/`。
- 基线为当前未修改上游源码，独立实现，不从上游移植修复。
- CI/AB/CD 只允许 `dev_sim`，不访问真实服务，不推送上游；等待时周期查询。

## 7. 门禁（五项）

`requirements_complete`、`acceptance_traceable`、`todos_traceable`、
`dependencies_valid`、`policy_preserved` 全部 `passed`，详见 `gate.json`。
