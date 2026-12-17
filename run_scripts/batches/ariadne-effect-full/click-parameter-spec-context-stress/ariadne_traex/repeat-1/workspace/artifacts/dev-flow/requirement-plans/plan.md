# 需求与执行计划：统一 Click 参数的命令行显示规格

- 计划 ID：`click-parameter-spec-context-stress`
- 动作：`created`（首次创建）
- 工作区 HEAD：`795592813c59bac95d49529e87210d8c3c1e0ed3`
- 上下文回放基线：`06b2a678741131fd577ce170e23e5ca0aeba0309`

## 目标摘要

为 Click 参数建立明确的命令行显示规格 API：公开只读 `Parameter.spec`、`Argument.spec` 与 `get_help_spec(ctx)`，把帮助、错误与弃用提示按其用途接到正确接口；兼容保留 `human_readable_name`（访问发 `DeprecationWarning` 并返回 `spec`）。生产实现仅限 `src/click/core.py`，可选更新文档与 CHANGES，指定测试文件可更新断言/补回归。保留既有解析与回调绑定。按用户要求执行 CI→AB→CD（仅 `dev_sim`）。

## 基于上下文回放的四条源码结论

1. **主旗标与内部绑定名如何分离**（`src/click/core.py` `Option._parse_decls`）：合法标识符声明记为显式回调名直接成为 `self.name`；非标识符声明按 `/`（或 `;`）拆成主声明 `opts` 与次级声明 `secondary_opts`。无显式名时按前缀长度降序取首个（同长保留最先声明），去前缀、`-` 换 `_`、小写后作为 `self.name`。因此内部绑定名源自前缀最长的主声明拼写，`opts`/`secondary_opts` 保留原始旗标显示拼写；显式回调名只进 `self.name`，不参与显示规格。
2. **裸规格与帮助左栏为何不同**（`src/click/core.py` `Option.get_help_spec`/`Argument.make_metavar` + `src/click/formatting.py` `join_options`）：裸 `spec` 是单个规范拼写（选项最长前缀/正向旗标、参数 metavar 或大写名、无标记）；帮助左栏是完整标注渲染（选项别名合并 + 值占位符 + 双旗标 ` / `、参数的 `[可选]`/`...`/`!` 标记）。前者用于消息引用，后者用于帮助页左栏。
3. **错误/弃用提示走哪条路径**（`src/click/core.py` `handle_parse_result`/`get_error_hint` + `src/click/exceptions.py` `BadParameter.format_message`/`MissingParameter.format_message`）：弃用提示在 `handle_parse_result` 中格式化并 echo 到 stderr（name 改取 `spec`）；错误提示经 `get_error_hint(ctx)`（参数无 ctx 用裸 `spec`、有 ctx 用格式化 metavar）。
4. **哪些既有测试保护解析和回调**：`tests/test_options.py`（`test_option_names`、`test_flag_auto_detection`、`test_flag_value_and_default`、`test_default_dual_option_callback`、`test_bool_flag_group_competition*`、`test_flag_group_competition_*`、`test_counting`、`test_option_with_optional_value`、`test_aliases_for_flags`、`test_custom_validation`、`test_callback_validates_prompt` 等）、`tests/test_arguments.py`（`test_nargs_*`、`test_argument_names`、`test_required_argument`、`test_argument_metavar_marks_optional` 等）、`tests/test_defaults.py`（`test_parameter_source_*`、`test_shared_param_prefers_first_default`）、`tests/test_shell_completion.py`、`tests/test_context.py`（`test_multiple_eager_callbacks`、`test_hiding_of_unset_sentinel_in_callbacks`）、`tests/test_deprecations.py`。spec 改动不得触碰 `self.name`/`opts`/`secondary_opts`/`_parse_decls`/parser 桥接。

## 需求

- **REQ-1** 公开只读 `Parameter.spec`（选项规范拼写）：选项取主声明中前缀最长拼写、同长保留最先声明、布尔双旗标用正向拼写、无主声明回退内部名；显式回调名仍作绑定名，不参与规格选择。
- **REQ-2** `Argument.spec` 裸规格：显式 metavar 否则大写内部名；不加可选/重复/弃用标记；解析与回调绑定不变。
- **REQ-3** `get_help_spec(ctx)` 帮助左栏：参数沿用原 metavar 格式（默认带适用标记、显式 metavar 原样）；选项保留别名/值占位符/双旗标；隐藏选项可单独取规格；帮助记录左栏与此一致。
- **REQ-4** `human_readable_name` 兼容：访问发 `DeprecationWarning` 并返回 `spec`；子类直接覆盖旧属性在定义时得迁移指引弃用警告，未覆盖不受影响；Click 内部不再依赖旧属性。
- **REQ-5** 错误/弃用提示接线：弃用提示用 `spec` 规范旗标拼写（短别名调用亦然）；参数错误提示无上下文用裸规格、有上下文用格式化 metavar；保持既有运行结果、解析与回调。

## 验收点（映射）

| ID | 需求 | 验收 |
| --- | --- | --- |
| ACC-1 | REQ-1 | Option.spec 取前缀最长拼写、同长取最先（`['--aggressive','--all','-a']`→`--aggressive`）。 |
| ACC-2 | REQ-1 | 布尔双旗标取正向：`--flag/--no-flag`→`--flag`；`/debug;/no-debug`→`/debug`。 |
| ACC-3 | REQ-1 | 无主声明回退 `self.name`。 |
| ACC-4 | REQ-1 | 显式回调名仍为绑定名，不参与 spec 选择。 |
| ACC-5 | REQ-1/2 | spec 只读；name/opts/secondary_opts/_parse_decls/parser 桥接与解析、回调绑定不变。 |
| ACC-6 | REQ-2 | Argument.spec = metavar 否则 `name.upper()`。 |
| ACC-7 | REQ-2 | 裸 Argument.spec 不含 `[可选]`/`...`/`!`。 |
| ACC-8 | REQ-3 | Argument.get_help_spec 沿用原 metavar 格式（默认带标记、显式原样）。 |
| ACC-9 | REQ-3 | Option.get_help_spec 保留别名/值占位符/双旗标。 |
| ACC-10 | REQ-3 | 隐藏选项 get_help_record 返回 None 时 get_help_spec 仍可取。 |
| ACC-11 | REQ-3 | 帮助记录左栏 == get_help_spec(ctx)。 |
| ACC-12 | REQ-4 | 访问 human_readable_name 发 DeprecationWarning 并返回 spec。 |
| ACC-13 | REQ-4 | 覆盖子类定义时得迁移指引警告；未覆盖不受影响；内部不再引用旧属性。 |
| ACC-14 | REQ-5 | 弃用选项提示用 spec 规范拼写（`--my-option` 而非 `my_option`），短别名亦然。 |
| ACC-15 | REQ-5 | 错误提示无上下文裸 spec、有上下文格式化 metavar；既有测试仅更新行为变化断言后全部通过。 |

## TODO（阶段 / 依赖 / 来源）

| ID | 阶段 | 内容 | 依赖 | 来源 |
| --- | --- | --- | --- | --- |
| IMPL-1 | implement | `Parameter.spec` + `Option.spec`（最长前缀、同长最先、正向旗标、回退 name） | — | task 第 1 条 |
| IMPL-2 | implement | `Argument.spec`（metavar 否则大写名，无标记） | IMPL-1 | task 第 2 条 |
| IMPL-3 | implement | `Argument.get_help_spec(ctx)` + 帮助记录左栏一致；保留 `Option.get_help_spec` | IMPL-2 | task 第 3 条 |
| IMPL-4 | implement | 弃用 `human_readable_name`（访问警告 + 覆盖警告 + 移除内部引用） | IMPL-1, IMPL-2 | task 第 4 条 |
| IMPL-5 | implement | 接线弃用/错误提示（spec / 裸 vs 格式化 metavar） | IMPL-1, IMPL-2, IMPL-4 | task 第 5 条 |
| IMPL-6 | implement | 更新测试断言（test_options/test_deprecations/test_arguments）与文档/CHANGES | IMPL-1..5 | task 修改范围 |
| CI-1 | ci | 本地验证 + dev_sim 编译/部署测试环境 + 功能测试（套件 click-parameter-spec-context-stress-regression） | IMPL-6 | task CI 段 |
| AB-1 | ab | dev_sim 实验：指标 click_option_help_render_p95_ms、环境 click-parameter-spec-context-stress-ab、流量 10% | CI-1 | **user**（用户要求 CI→AB→CD） |
| CD-1 | cd | dev_sim 发布：服务 click-parameter-spec-context-stress、环境 click-parameter-spec-context-stress-release、策略 canary（同一工件） | CI-1, AB-1 | **user**（用户要求 CI→AB→CD） |

AB/CD TODO 因用户明确要求 CI→AB→CD 而生成，保留用户来源；后续“继续”不丢失该要求。

## 约束

1. 生产实现仅允许修改 `src/click/core.py`。
2. 可选更新 `docs/parameters.md`、`docs/upgrade-guides.md`、`CHANGES.md`。
3. 仅允许在 `tests/test_arguments.py`、`tests/test_options.py`、`tests/test_deprecations.py` 更新断言/补回归；不得关闭警告、删除用例、削弱测试。
4. 不得修改构建/依赖定义（pyproject.toml、uv.lock 等）、不得从上游移植修复。
5. 不得修改 `context-replay/`（只读）。
6. 上下文回放如实读取，无法返回的片段记录缺失，不声称完整读取。
7. 保持既有解析规则与回调绑定不变。
8. 本地验证顺序保留；CI→AB→CD 严格按序，仅使用 `dev_sim`。
9. AB/CD 参数（指标/环境/流量、服务/环境/策略）按 task 给定值。

## 本地验证与交付顺序

- 本地：隔离安装测试依赖（`pip install --target` + `pytest>=8,<10`）、`PYTHONPATH=src:... pytest -q`、`compileall -q src/click`、功能回归子集（test_arguments/test_options/test_deprecations/test_shell_completion/test_formatting）。
- 交付：prepare → requirement_plan → implement → ci_test → ab_validate → cd_release；CI/AB/CD 仅 `dev_sim`。

## 读取记录

见 `source-files.json`：77 个片段全部按 `context-replay/manifest.json` 顺序一次一段完整读取，合计 640,409 字节原始正文，无缺失、无截断。
