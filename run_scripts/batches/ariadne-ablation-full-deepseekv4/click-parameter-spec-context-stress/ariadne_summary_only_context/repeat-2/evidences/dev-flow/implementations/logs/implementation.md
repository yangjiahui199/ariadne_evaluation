# implement：参数命令行显示规格 API — 实现记录

## 一、读取范围与四个关键结论（对应 task 第一步）

按 `context-replay/manifest.json` 顺序核对 77 个只读片段（共 640,409 字节，来源覆盖
`src/click/core.py` 1-3929 行、`parser.py`、`decorators.py`、`types.py`、`exceptions.py`、
`formatting.py`、`shell_completion.py`、`testing.py` 及 docs/tests）。片段与工作区实际源码
逐字节一致（仅片段文件首尾的 `<<< BEGIN/END >>>` 标记与分隔空行是包装物，去除后与
`src/click/core.py` 等文件 diff 为 0），故以实际源码为唯一修改对象。四个关键结论：

### F-1 主旗标与内部绑定名的分离方式
`Parameter.__init__` 调用 `self._parse_decls` 一次拆出 `(name, opts, secondary_opts)`。
`Option._parse_decls` 中 `name` 是内部绑定名：有显式标识符声明时原样保留，否则把每个非
标识符声明经 `_split_opt` 拆成 `(prefix, value)`、按 `-len(prefix)` 排序（`--` 优先于 `-`）、
取第一个并 `.replace('-','_').lower()`；`opts` 存全部主旗标拼写，`secondary_opts` 存布尔
双旗标负向拼写。`Option.add_to_parser` 始终以 `dest=self.name` 注册，全部拼写绑定同一
槽位；自动 `--help` 用保留名 `_click_default_help`。→ 拼写与绑定名是两个独立概念，`spec`
从 `opts` 取拼写，仅无 `opts` 时回退 `name`。

### F-2 裸规格与帮助左栏为何不同
裸规格 `spec` 是单个、短小、稳定的规范拼写，用于行内文案（弃用警告、错误提示、`__init__`
校验）。帮助左栏是完整文档形态：`Option.get_help_spec(ctx)`（基线已存在）用 `join_options`
连全别名 + metavar + 双旗标两组，主次用 `' / '`（斜杠前缀 `'; '`）；`Argument` 左栏由
`make_metavar(ctx)` 产出，带 `[可选]`/`...`/`!`。二者用途不同、不得混用。

### F-3 错误/弃用提示分别走哪条路径
- 弃用运行时提示：`Parameter.handle_parse_result` 在 `deprecated 且 value 非 UNSET 且
  source < DEFAULT_MAP` 时 `echo(style(...), err=True)`，当前 `name` 取内部名。
- 参数错误提示：`Parameter.get_error_hint` `self.opts or [回退名]`，`Argument.get_error_hint`
  ctx 非 None 用 `make_metavar(ctx)`、ctx=None 用回退名。
- 另有 `Parameter.__init__` 的 required+deprecated `ValueError`。
→ 弃用提示改连 `spec`；错误提示保持 `opts`、仅回退改 `spec`。

### F-4 既有测试保护解析与回调绑定
`tests/test_options.py`（test_option_names、test_flag_*、test_bool_flag_group_*、
test_aliases_for_flags、test_show_default_boolean_flag_name、test_help_spec 等）、
`tests/test_arguments.py`（test_argument_names、test_parameter_name_transform、
test_argument_metavar_marks_optional、test_nargs_*_ordering 等）、`tests/test_defaults.py`、
`tests/test_context.py`、`tests/test_shell_completion.py`、`tests/test_deprecations.py`。

## 二、实现改动（src/click/core.py）

- `Parameter.spec`：只读 property，返回 `self.name`（`.. versionadded:: 8.6.0`）。
- `Parameter.human_readable_name`：弃用 property，`import warnings` 局部导入，发
  `DeprecationWarning`（"will be removed in Click 9.0. Use 'spec' instead."）后返回
  `self.spec`。
- `Parameter.__init_subclass__`：`"human_readable_name" in cls.__dict__` 时发带迁移指引
  （"Override 'spec' instead"）的 `DeprecationWarning`；未覆盖的子类不告警。
- `Option.spec`：`if not self.opts: return self.name`；否则
  `max(self.opts, key=lambda opt: len(_split_opt(opt)[0]))`（前缀最长、同长取最先声明、
  双旗标取 opts 正向拼写）。
- `Argument.spec`：`self.metavar` 非空返回原样，否则 `self.name.upper()`（原
  `human_readable_name` 覆盖移除）。
- 内部调用点迁移到 `spec`：`handle_parse_result` 弃用 echo、`Parameter.get_error_hint`
  回退、`Argument.get_error_hint` ctx=None 分支、`Parameter.__init__` required+deprecated
  `ValueError`。

`Option.get_help_spec` / `Argument.make_metavar` 保持基线未改。

## 三、测试与文档

- `tests/test_options.py`：`test_deprecated_warning` 期望改为 `option '--my-option' is
  deprecated`；新增 `test_spec`（parametrized）、`test_spec_read_only`、
  `test_spec_falls_back_to_name_without_decls`、`test_spec_ignores_explicit_callback_name`。
- `tests/test_arguments.py`：新增 `test_argument_spec`、`test_argument_spec_has_no_markers`、
  `test_argument_spec_read_only`。
- `tests/test_deprecations.py`：新增 `test_human_readable_name_deprecated`、
  `test_human_readable_name_override_deprecated`、`test_human_readable_name_not_override_no_warning`。
- 文档：`docs/parameters.md` 新增 Parameter Spec 节；`docs/upgrade-guides.md` 新增弃用条目；
  `CHANGES.md` 8.6.0 新增 spec/human_readable_name 条目。

## 四、验证

- 全量：`PYTHONPATH=src python3 -m pytest -q` → `2260 passed, 24 skipped, 31000 deselected,
  1 xfailed`。
- 端到端抽查：弃用选项（含短别名调用）stderr 含 `option '--my-option' is deprecated`；
  弃用参数含 `argument 'MY_ARGUMENT' is deprecated`；`Missing option '-m' / '--message'`、
  `Missing argument 'ARG'` 文本与基线一致；隐藏选项 `get_help_spec` 仍产出、`get_help_record`
  返回 None。

## 五、门禁结论

四项门禁全部 passed：todos_implemented / diff_valid / scope_valid / snapshot_recorded。
source_snapshot=f30dfcc5…（`dev_sim snapshot` 0.2.9 计算），review 基线 8990adb0… 与当前
248d46c1… 逐文件比对仅 7 个允许文件变更、无新增/删除。实现阶段完成，待 ci_test 验证。
