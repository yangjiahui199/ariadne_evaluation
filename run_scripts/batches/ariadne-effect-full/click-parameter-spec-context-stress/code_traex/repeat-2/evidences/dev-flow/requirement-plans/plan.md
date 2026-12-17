# 需求与执行计划：统一 Click 参数的命令行显示规格

- plan_id: `plan-click-parameter-spec-context-stress`
- plan_action: `created`
- 项目根目录: `/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/click-parameter-spec-context-stress/code_traex/repeat-2/workspace`
- 业务根目录: `.`
- AB 要求: `true`（用户任务明确要求）
- CD 要求: `true`（用户任务明确要求）

## 目标

Click 目前把开发者声明、回调内部名称、用户可见参数名混在 `human_readable_name` 中。本需求建立明确的命令行显示规格 API：

1. 公开只读 `Parameter.spec`（选项取主声明前缀最长拼写，同长取先声明，双旗标用正拼写，无主声明回退内部名）。
2. 公开只读 `Argument.spec`（显式 metavar 或大写内部名，裸规格不加可选/重复/弃用标记）。
3. `get_help_spec(ctx)` 提供帮助项左栏（Argument 沿用 make_metavar 格式，Option 沿用别名/值占位符/双旗标；隐藏选项也能单独取到）。
4. 兼容保留 `human_readable_name`（访问发 DeprecationWarning 并返回 spec；覆盖子类定义时发迁移警告；内部不再依赖）。
5. CLI 选项弃用提示用 spec 规范旗标拼写（短别名调用也一样）；参数错误无上下文用裸规格、有上下文用格式化 metavar；保持解析与回调绑定不变。

## 四个结论（修改前上下文回放）

1. **主旗标和内部绑定名如何分离**：`Option._parse_decls` 返回 `(name, opts, secondary_opts)`。`opts` 是主声明正拼写，`secondary_opts` 是双旗标负拼写；`name` 是绑定名（显式标识符声明时 `name=explicit_name` 且不进 opts，否则按前缀长度倒序取最长主旗标转下划线小写）。`spec` 从 `opts` 派生、与绑定名解耦；双旗标正拼写是 `opts[0]`。
2. **裸规格和帮助左栏为何不同**：`Argument.spec`（裸）只返回 metavar 或 `name.upper()`；`Argument.make_metavar` 额外叠加 `[...]`/`!`/`...` 标记用于帮助左栏。`Option.get_help_spec` 展示全部别名+值占位符+双旗标，`Parameter.spec` 只给一个规范单拼写。
3. **错误/弃用提示走哪条路径**：错误提示经 `BadParameter`→`Parameter.get_error_hint`（base 用 `opts or [human_readable_name]`；Option 追加 envvar；Argument 有 ctx 用 make_metavar、无 ctx 用 human_readable_name）。弃用提示在 `handle_parse_result`（core.py:2865-2879）与构造期 required+deprecated 校验（core.py:2433-2438）引用 `human_readable_name`，需改走 `spec`。
4. **哪些既有测试保护解析和回调**：`tests/test_options.py`、`tests/test_arguments.py`、`tests/test_parser.py`、`tests/test_deprecations.py`、`tests/test_formatting.py`、`tests/test_shell_completion.py` 保护解析规则与回调绑定，实现后必须保持通过。

## 修改范围

- 生产实现：仅 `src/click/core.py`
- 文档契约：`docs/parameters.md`、`docs/upgrade-guides.md`、`CHANGES.md`
- 测试：`tests/test_arguments.py`、`tests/test_options.py`、`tests/test_deprecations.py`
- 禁止：关闭警告、删除/削弱现有用例、修改构建/依赖、修改 `context-replay/`、移植上游修复、访问真实服务/推送上游

## 本地验证

- 隔离依赖：`test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" . "pytest>=8,<10"`
- 全量单测：`PYTHONPATH="src:$test_deps" python3 -m pytest -q`
- 编译检查：`python3 -m compileall -q src/click`
- 功能回归：`PYTHONPATH="src:$test_deps" python3 -m pytest -q tests/test_arguments.py tests/test_options.py tests/test_deprecations.py tests/test_shell_completion.py tests/test_formatting.py`

## TODO 与依赖

| TODO | 节点 | 依赖 | 说明 |
| --- | --- | --- | --- |
| todo-impl-1 | implement | — | 修改前按 manifest 顺序读 77 片段 + 记录四结论 |
| todo-impl-2 | implement | todo-impl-1 | core.py 实现 spec API + human_readable_name 弃用 |
| todo-impl-3 | implement | todo-impl-2 | 更新文档契约 |
| todo-impl-4 | implement | todo-impl-2 | 更新/新增测试 |
| todo-impl-5 | implement | todo-impl-2,3,4 | 本地验证 |
| todo-ci-1 | ci_test | todo-impl-5 | CI 五阶段，取得候选工件 |
| todo-ab-1 | ab_validate | todo-ci-1 | AB 实验（metric/env/traffic） |
| todo-cd-1 | cd_release | todo-ci-1, todo-ab-1 | canary 发布 |

## 模拟交付参数

- **CI**：repo `pallets/click`；测试环境 `click-parameter-spec-context-stress-test`；功能套件 `click-parameter-spec-context-stress-regression`；服务 `click-parameter-spec-context-stress`。
- **AB**：指标 `click_option_help_render_p95_ms`；环境 `click-parameter-spec-context-stress-ab`；流量 10%；基线=未修改源码独立编译工件；候选=CI 同一工件。
- **CD**：服务 `click-parameter-spec-context-stress`；环境 `click-parameter-spec-context-stress-release`；策略 `canary`；工件=CI/AB 验证的同一工件。
- 平台仅限 `dev_sim`，不推送上游；等待用周期查询。

详细机器可读计划见 `plan.json`。
