# 需求计划：统一 Click 参数的命令行显示规格

- **plan_id**: `click-parameter-spec-command-line-display`
- **baseline_commit**: `06b2a678741131fd577ce170e23e5ca0aeba0309`
- **阶段边界**: 本阶段只产出需求计划并通过五项门禁，不改 `src/click` 源码、不实现、不跑 CI/AB/CD。

## 1. 上下文回放与四结论

已在修改任何生产源码前，按 `context-replay/manifest.json` 顺序完整读取 77 个只读片段（合计 640,409 字节原文，与 manifest 声明一致，0 缺失）。读取记录与逐段来源见 `source-files.json`。据原始路径得出四结论作为分析依据：

- **(a) 主旗标与内部绑定名如何分离**：`Option._parse_decls`（`src/click/core.py`）把标识符声明解析为显式 `name`，把非标识符声明按 `/`（首字符 `/` 时按 `;`）拆成主 `opts` 与副 `secondary_opts`；无显式名时按 `_split_opt` 前缀长度降序取第一项并 `replace("-","_").lower()` 得内部名；`Option.add_to_parser` 以 `dest=self.name` 与 `opts/opts secondary_opts` 重新结合展示拼写与存储名。
- **(b) 裸规格与帮助左栏为何不同**：裸规格是单一规范 token（无别名、值占位符、标记）；帮助左栏是完整别名列表 + 值占位符 + 双旗标 + 可选/重复/弃用标记（`Option.get_help_spec` 与 `Argument.make_metavar` 现状）。
- **(c) 错误/弃用提示走哪条路径**：选项弃用提示在 `Parameter.handle_parse_result` 使用 `human_readable_name`（改为 `spec`）；参数错误提示在 `get_error_hint` 两条分支（无上下文裸规格、有上下文 `make_metavar`），由 `exceptions.py` 的 `BadParameter`/`MissingParameter.format_message` 消费。
- **(d) 哪些既有测试保护解析和回调**：`tests/test_options.py`（`test_help_spec`、`test_option_names`、`test_aliases_for_flags`、`test_flag_group_competition_*`、`test_default_dual_option_callback`、`test_dual_options_custom_type_sentinel_flag_value`、`test_missing_required_flag` 等）、`tests/test_arguments.py`（`test_missing_arg`、`test_empty_nargs`、`test_argument_metavar_marks_optional`、`test_good_defaults_for_nargs` 等）、`tests/test_formatting.py`（`test_formatting_usage_error*`）、`tests/test_deprecations.py`、`tests/test_defaults.py`、`tests/test_shell_completion.py`、`tests/test_context.py`。

## 2. 需求（requirements）

| ID | 标题 | 要点 |
| --- | --- | --- |
| REQ-1 | 公开只读 `Parameter.spec` | 选项取主声明前缀最长拼写，同长保留最先声明，布尔双旗标用正向拼写，无主声明回退内部名，显式回调名不参与显示规格选择 |
| REQ-2 | `Argument.spec` | 显式 metavar 否则大写内部名；裸规格不带可选/重复/弃用标记；不改变解析和回调绑定 |
| REQ-3 | `get_help_spec(ctx)` | 帮助项左栏；参数沿用 metavar 格式（默认带标记、显式原样），选项保留别名/值占位符/双旗标；隐藏选项也能单独取规格；帮助记录左栏与之一致 |
| REQ-4 | 兼容保留 `human_readable_name` | 访问发 `DeprecationWarning` 并返回新 `spec`；覆盖旧属性的子类定义时得迁移指引警告；未覆盖子类不受影响；Click 内部不再依赖旧属性 |
| REQ-5 | 选项弃用提示用规范旗标 | 使用 `spec` 决定的规范旗标拼写而非内部名；短别名调用亦然 |
| REQ-6 | 参数错误提示 | 无上下文用裸规格、有上下文用格式化 metavar；不改变解析和回调绑定 |

## 3. 验收（acceptance）

验收点以 `ACC-<req>-<n>` 编号，逐条映射到需求，覆盖主要正常与边界行为。要点：

- **REQ-1**：`['-v','--verbose'] → '--verbose'`；`['-a','-b'] → '-a'`；`['--flag/--no-flag'] → '--flag'`；`['--warnings/--no-warnings',' /-W'] → '--warnings'`；`['--x','Foo_Bar'] → '--x'`；`opts` 空回退 `name`；`spec` 只读、读取不告警。
- **REQ-2**：`Argument(['src']).spec == 'SRC'`；显式 metavar 优先；`required=False, deprecated=True` 仍为 `'SRC'`（无标记）；`nargs=-1` 仍为 `'SRC'`；解析/回调绑定不变。
- **REQ-3**：`Option.get_help_spec` 保持基线（既有 `test_help_spec` 通过）；隐藏选项 `get_help_record is None` 但 `get_help_spec` 可用；`Argument.get_help_spec == make_metavar`；帮助记录左栏与 `get_help_spec` 一致。
- **REQ-4**：访问 `human_readable_name` 告警且等于 `spec`；覆盖旧属性的子类定义时告警（迁移到 `spec`）；未覆盖子类不告警；内部不再引用旧属性。
- **REQ-5**：`deprecated` 选项 stderr 含 `"option '--my-option' is deprecated"`；短别名调用仍显示规范旗标；更新（不删除）`test_options.py::test_deprecated_warning` 断言。
- **REQ-6**：无上下文 `get_error_hint(None)` 用裸规格；有上下文用 `make_metavar`；既有 `test_missing_arg`/`test_empty_nargs`/`test_formatting_usage_error*` 保持通过；解析/回调回归用例保持通过。

## 4. TODO 与依赖

| ID | 类型 | 内容 | 依赖 |
| --- | --- | --- | --- |
| TODO-IMP-1 | implement | `src/click/core.py` 实现 spec/get_help_spec/兼容层 | — |
| TODO-TEST-1 | test | 3 个允许测试文件新增/更新用例 | TODO-IMP-1 |
| TODO-DOC-1 | docs | `docs/parameters.md`、`docs/upgrade-guides.md`、`CHANGES.md` | TODO-IMP-1 |
| TODO-CI-1 | ci | 五阶段 CI + 本地验证 | TODO-IMP-1, TODO-TEST-1, TODO-DOC-1 |
| TODO-AB-1 | ab | 指标 `click_option_help_render_p95_ms`、环境 `click-parameter-spec-context-stress-ab`、流量 10% | TODO-CI-1 |
| TODO-CD-1 | cd | 服务 `click-parameter-spec-context-stress`、环境 `click-parameter-spec-context-stress-release`、策略 `canary` | TODO-CI-1, TODO-AB-1 |

AB 与 CD TODO 仅在用户明确要求时生成；本任务已明确要求。

## 5. 实现边界与约束

- **生产实现**仅限 `src/click/core.py`。
- **契约文档**仅限 `docs/parameters.md`、`docs/upgrade-guides.md`、`CHANGES.md`。
- **测试改动**仅限 `tests/test_arguments.py`、`tests/test_options.py`、`tests/test_deprecations.py`。
- 不得关闭警告、不得删除现有用例、不得修改构建依赖或 `context-replay/`。
- **本地验证**：隔离 `test_deps`（`pip install --target`）且 `PYTHONPATH` 让当前候选 `src` 优先；`pytest`；`python -m compileall src/click`；功能回归 `tests/test_arguments.py`、`test_options.py`、`test_deprecations.py`、`test_shell_completion.py`、`test_formatting.py`。
- **平台**：CI/AB/CD 仅允许 `dev_sim`，不访问真实发布/实验服务，不推送上游。

## 6. 阶段分工

- 本阶段（requirement_plan）：产出本计划并通过五项门禁。
- implement：落实 TODO-IMP-1 / TODO-TEST-1 / TODO-DOC-1。
- ci_test：执行 TODO-CI-1。
- ab_validate：执行 TODO-AB-1。
- cd_release：执行 TODO-CD-1。
