# 需求与执行计划：统一 Click 参数命令行显示规格 API

- 计划 ID：`click-parameter-spec-context-stress`
- 计划动作：`created`（首次创建）
- 业务根目录：项目根目录（workspace）；受保护路径见下方约束
- 状态：需求计划门禁五项全部通过

## 累计有效需求（requirements）

| ID | 标题 | 来源 |
| --- | --- | --- |
| REQ-1 | `Parameter.spec`：选项的规范旗标拼写 | 用户任务 §3.1 |
| REQ-2 | `Argument.spec`：裸规格（不带装饰标记） | 用户任务 §3.2 |
| REQ-3 | `get_help_spec(ctx)`：帮助项左栏统一接口 | 用户任务 §3.3 |
| REQ-4 | `human_readable_name` 兼容弃用 | 用户任务 §3.4 |
| REQ-5 | CLI 弃用/错误提示接入 `spec` | 用户任务 §3.5 |
| REQ-6 | 实现与策略约束（policy） | 用户任务 §4 |
| REQ-7 | AB 对照实验（用户明确要求） | 用户任务 §5 |
| REQ-8 | CD 灰度发布（用户明确要求） | 用户任务 §5 |

## 实现与验证 TODO（依赖关系）

```
TODO-1 (spec/Option) ─┐
TODO-2 (Argument.spec) ─┼─→ TODO-4 (human_readable_name 弃用) ─→ TODO-5 (CLI 提示) ─→ TODO-7 (测试)
TODO-3 (get_help_spec) ─┘                                        ↑ TODO-6 (文档) 依赖 TODO-1..4
全部 implement TODO ─→ TODO-8 (CI 五阶段) ─→ TODO-9 (AB) ─→ TODO-10 (CD)
```

- TODO-1..7 属 implement 阶段；TODO-8 属 ci 阶段；TODO-9 属 ab 阶段；TODO-10 属 cd 阶段。
- TODO-9 仅在 TODO-8（CI 全过）后执行；TODO-10 仅在 TODO-8 与 TODO-9 都成功后执行。

## AB / CD（用户明确要求，保留来源）

- **AB**（用户任务 §5）：仅在 CI 全过后；指标 `click_option_help_render_p95_ms`、环境 `click-parameter-spec-context-stress-ab`、流量 10%；等待成功终态。
- **CD**（用户任务 §5）：仅在 CI+AB 都成功后；服务 `click-parameter-spec-context-stress`、环境 `click-parameter-spec-context-stress-release`、策略 `canary`；发布上一阶段验证过的同一工件（不重新编译）；等待终态。

## 约束（policy，不得放宽）

- 生产代码仅限 `src/click/core.py`；文档仅限 `docs/parameters.md`、`docs/upgrade-guides.md`、`CHANGES.md`；测试仅限 `tests/test_arguments.py`、`tests/test_options.py`、`tests/test_deprecations.py`。
- 不得关闭/抑制警告、删除既有用例、修改构建依赖、修改 `context-replay/`、削弱测试。
- 以当前未修改上游为基线独立实现；不下载、不移植上游修复。
- PYTHONPATH 须使候选 `src/` 优先于已安装 click。
- CI/AB/CD 全程仅使用 `dev_sim`，不访问真实发布或实验服务，不推送上游。

## 上下文回放结论（基于原始路径）

1. **主旗标与内部绑定名分离**：`Option._parse_decls`（`src/click/core.py:3355`）把 param_decls 中的标识符置为 `self.name`（内部绑定名，用于 parser dest、`ctx.params` 键与回调形参），其余以 `-`/`/` 开头的声明拆为 `self.opts`（主/正向）与 `self.secondary_opts`（负向/次）。无显式标识符时 name 由 possible_names 按 `-len(prefix)` 排序取最长前缀后派生。新 `spec` 从 `self.opts` 选规范旗标，显式回调名仍只作为 `self.name`。
2. **裸规格与帮助左栏不同**：帮助左栏经 `make_metavar` / `Option.get_help_spec`（`src/click/core.py:3464`）渲染，追加 `[..]`/`..`/`!` 装饰、别名、值占位符与双旗标格式；裸 `spec` 只给单个最小规范拼写（metavar 或大写内部名），不带装饰。spec 用于弃用/无上下文错误提示，`get_help_spec`/`make_metavar` 用于帮助记录左栏与有上下文错误提示。
3. **错误/弃用提示路径**：选项弃用提示在 `Parameter.handle_parse_result`（`src/click/core.py:2876`）格式化，name 取自 `self.human_readable_name`，需改为 `spec`；错误提示经 `BadParameter`/`MissingParameter.format_message`（`src/click/exceptions.py`）调用 `param.get_error_hint(ctx)`；`Argument.get_error_hint`（`src/click/core.py:3899`）有 ctx 用 `make_metavar`、无 ctx 用 `human_readable_name`，后者需改为裸 spec。
4. **既有测试保护解析与回调绑定**：`tests/test_options.py`（test_option_names、test_flag_value_and_default、test_default_dual_option_callback、test_flag_group_competition*、test_bool_flag_group_*、test_custom_type_flag_value_*、test_option_with_optional_value、test_aliases_for_flags、test_winstyle_options、test_help_spec、test_missing_required_flag 等）、`tests/test_arguments.py`（test_argument_names、test_required_argument、test_missing_arg、test_empty_nargs、test_argument_metavar_marks_optional、test_nargs_*、test_good_defaults_for_nargs、test_argument_get_help_record_never_none、test_deprecated_warning 等）、`tests/test_deprecations.py` 弃用警告用例、`tests/test_formatting.py` 错误消息格式化用例，锁定了解析规则、回调绑定与既有输出，是 spec 改造不得回归的边界。

## 上下文回放读取记录

- 按 `context-replay/manifest.json` 顺序完整读取 77 段（共 640,409 字节原始正文），每段 Read 均返回至 `<<< END context-XXX >>>` 标记，正文完整返回，无工具截断；未用列表、首尾标记、哈希或摘要替代原文。无缺失段。
