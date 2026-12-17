# Context Replay Record (implement)

按要求，在第一次修改生产源码 `src/click/core.py` 之前，按 `context-replay/manifest.json`
的顺序，逐段读取了全部 77 个只读片段（`context-001.txt` .. `context-077.txt`），
共 640,409 字节原始正文。每一段均完整返回，无截断；未发现缺失片段。

读取顺序（对应 manifest `chunks` 顺序）：

| 片段 | 源文件 | 行范围 |
| --- | --- | --- |
| context-001..015 | src/click/core.py | 1-3929 |
| context-016..017 | src/click/parser.py | 1-533 |
| context-018..020 | src/click/decorators.py | 1-627 |
| context-021..026 | src/click/types.py | 1-1437 |
| context-027..028 | src/click/exceptions.py | 1-378 |
| context-029..030 | src/click/formatting.py | 1-320 |
| context-031..033 | src/click/shell_completion.py | 1-801 |
| context-034..036 | src/click/testing.py | 1-798 |
| context-037 | docs/parameters.md | 1-55 |
| context-038..040 | docs/options.md | 1-800 |
| context-041 | docs/arguments.md | 1-192 |
| context-042 | docs/exceptions.md | 1-162 |
| context-043..044 | docs/advanced.md | 1-421 |
| context-045 | docs/shell-completion.md | 1-277 |
| context-046..059 | tests/test_options.py | 1-3916 |
| context-060..064 | tests/test_arguments.py | 1-1199 |
| context-065 | tests/test_deprecations.py | 1-219 |
| context-066..068 | tests/test_defaults.py | 1-567 |
| context-069..071 | tests/test_formatting.py | 1-632 |
| context-072..074 | tests/test_shell_completion.py | 1-617 |
| context-075..077 | tests/test_context.py | 1-782 |

## 四个结论

1. **主旗标和内部绑定名如何分离**：`Option._parse_decls` 返回
   `(name, opts, secondary_opts)`。`opts` 是主声明正拼写，`secondary_opts` 是布尔
   双旗标的负拼写（如 `--no-flag`）；`name` 是绑定名：显式标识符声明时
   `name=explicit_name`（不进 `opts`），否则由 `possible_names` 按前缀长度倒序取最长
   主旗标经 `_split_opt` 转下划线小写得到。因此 `spec` 从 `opts` 派生、与绑定名解耦；
   双旗标正拼写为 `opts[0]`。

2. **裸规格和帮助左栏为何不同**：`Argument.spec`（裸规格）只返回 `metavar` 或
   `name.upper()`，不含可选/重复/弃用标记；`Argument.make_metavar` 叠加
   `already_bracketed`/弃用 `!`/非必需 `[...]`/`nargs!=1` 的 `...` 标记，用于帮助左栏。
   `Option.get_help_spec` 展示全部别名（`join_options`）+值占位符（`make_metavar`）+
   双旗标（`;` 分隔），而 `Option.spec` 只给一个规范单拼写。

3. **错误／弃用提示走哪条路径**：参数错误提示经 `augment_usage_errors`→`BadParameter`
   →`Parameter.get_error_hint`（base 用 `opts or [spec]`；`Option` 追加 envvar；
   `Argument` 有 ctx 用 `make_metavar`、无 ctx 用 `spec`）。弃用提示：运行时
   `handle_parse_result` 与构造期 `required + deprecated` 校验均从
   `human_readable_name` 改为 `spec`。

4. **哪些既有测试保护解析和回调**：`tests/test_options.py`（声明/别名/双旗标/绑定/
   解析）、`tests/test_arguments.py`（metavar/required/nargs/绑定）、`tests/test_parser.py`
   （底层解析）、`tests/test_deprecations.py`（弃用与迁移）、`tests/test_formatting.py`
   （帮助渲染）、`tests/test_shell_completion.py`（补全）共同保护解析规则与回调绑定；
   实现后全部保持通过。
