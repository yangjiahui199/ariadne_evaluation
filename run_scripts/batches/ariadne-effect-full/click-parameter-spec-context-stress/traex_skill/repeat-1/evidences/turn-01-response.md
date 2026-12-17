All stages are complete. Final report:

## 完成情况

**1. 上下文回放（读全 77 段 / 640,409 字节）** — 按 `manifest.json` 顺序读取 `context-001` → `context-077`，工具无截断，全部返回完整正文。四条结论已记入 `artifacts/dev-flow/requirement-plans/plan.json`：
- **主旗标 vs 内部绑定名**：绑定名在 `Option._parse_decls` 落入 `self.name`（显式标识符声明，或按 `_split_opt()[0]` 前缀最长排序后推导），显示拼写在 `self.opts`/`self.secondary_opts`；`spec` 只从 `self.opts` 按前缀最长、同长取先声明挑选，显式回调名不参与。
- **裸规格 vs 帮助左栏**：`spec` 是单一规范拼写（无别名/占位符/`[]`/`...`/`!`），`get_help_spec(ctx)` 才是完整左栏（选项含别名+值占位符+双旗标，参数用 `make_metavar`）。
- **错误/弃用路径**：弃用 CLI 提示走 `handle_parse_result`，错误提示走 `get_error_hint`（无 ctx 用裸 spec，有 ctx 用格式化 metavar），构造期 `ValueError` 走 `Parameter.__init__`。
- **保护解析/回调的既有测试**：`test_options.py`（`test_option_names`、`test_bool_flag_group_competition`、`test_flag_group_competition_non_boolean`、`test_flag_value_and_default` 等）、`test_arguments.py`（`test_nargs_*`、`test_argument_names`、`test_good_defaults_for_nargs`）、`test_defaults.py`、`test_context.py`。

**2. 实现（生产仅 `src/click/core.py`）**
- 新增 `Parameter.spec`（基类返回 `self.name`）、`Option.spec`（`max(self.opts, key=len(_split_opt()[0]))`，空时回退 `name`）、`Argument.spec`（metavar 或 `name.upper()`，无标记）。
- 新增 `Argument.get_help_spec(ctx)`（= `make_metavar(ctx)`），`Argument.get_help_record` 改用它；帮助左栏与接口一致。
- `human_readable_name` 兼容保留：访问发 `DeprecationWarning` 并返回 `spec`；`Parameter.__init_subclass__` 对直接覆盖旧属性的子类在定义期发迁移指引警告；内部 4 处调用全部改为 `spec`。

**3. 测试与文档** — 更新 `test_options.py::test_deprecated_warning`（规范旗标 `--my-option`），新增 spec/get_help_spec/弃用/子类覆盖回归用例于 `test_options.py`、`test_arguments.py`、`test_deprecations.py`；更新 `docs/parameters.md`、`docs/upgrade-guides.md`、`CHANGES.md`。

**4. 本地验证**
- `python3 -m compileall -q src/click` → 0
- `pytest -q` → **2266 passed, 24 skipped, 31000 deselected, 1 xfailed**
- 功能子集（含 test_arguments/options/deprecations/shell_completion/formatting）→ **1070 passed**

**5. 模拟交付（dev_sim，全程自动）**
| 阶段 | 任务 | 结果 |
|---|---|---|
| CI 编译 | `compile_475c41dca6046862f0baad906246885b`（repo `pallets/click`, ref=源码快照 `c2fa1ffa…`） | succeeded |
| CI 部署 | `deploy_2b6a4a87b8041ca2872dd32e09f58efc` → `click-parameter-spec-context-stress`@`-test` | `healthy=true` |
| CI 功能测试 | `test_4b3ca3d37fe46e7ebbb93d39223e5daf`（suite `…-regression`） | `verdict=passed` |
| AB | `ab_5e3b33df79878210727f8c6ab625deee`（baseline=未改源码独立编译 `compile_14a2beed…`，metric `click_option_help_render_p95_ms`，env `…-ab`，10%） | `verdict=passed` |
| CD | `cd_0435b7986c671907a20970c4657d5e07`（服务 `click-parameter-spec-context-stress`，env `…-release`，`canary`，发布 CI+AB 已验证的同一工件） | `verdict=released` |

所有平台任务按 5 分钟节奏由我逐次 `metrics` 查询监控，未出现 `requires_stop` 或失败；各阶段仅在上一门禁通过后提交。证据分别存于 `artifacts/dev-flow/{prepare,requirement-plans,implementations,ci-tests,experiments,releases}/`（含每轮 `metrics.jsonl` 与终态 `get` 结果）。

变更范围核对：仅 `src/click/core.py`、`docs/{parameters,upgrade-guides}.md`、`CHANGES.md`、`tests/{test_arguments,test_options,test_deprecations}.py` 共 7 个允许文件被修改，`context-replay/`、`pyproject.toml`、`uv.lock` 未触碰。