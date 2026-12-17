# Rule Review：复核累计交付（T-CI-3 / R10 / A11）

- 计划：`artifacts/dev-flow/requirement-plans/plan.json`（`semver-index-protocol`）
- 实现：`artifacts/dev-flow/implementations/implementation.json`
- 基线：git HEAD `59ce8b03`（Benchmark baseline）
- 时间：2026-11-28T14:50:36Z

## 结论

通过。本轮为对已累计交付的 `Version.__getitem__` 索引协议成果的一致性复核（R10/A11/T-CI-3）。实际业务变更仅限四个允许文件，未改依赖、其他源码、其他测试文件或不相关行为；实现改动、边界行为、回归测试与用户可见说明四者一致；无 gratuitous 改动，无缺陷，未对本轮制造任何新改动。

## 一、变更范围核对（R4 → A5）

工作区相对 git HEAD `59ce8b03` 的实际业务变更仅限：

| 文件 | 变更内容 | 是否允许 |
| --- | --- | --- |
| `src/semver/version.py` | `import operator` + `Version.__getitem__` 逻辑与 docstring | 允许（`allowed_edit.production`） |
| `tests/test_index.py` | `_IndexLike`/`_IntOnly` 辅助类与回归用例 | 允许（`allowed_edit.tests`） |
| `docs/usage/access-parts-through-index.rst` | 索引协议说明与兼容例子 | 允许（`allowed_edit.docs`） |
| `changelog.d/+index-protocol.feature.rst` | 新闻片段（新增） | 允许（`allowed_edit.changelog`） |

- 未改依赖（`pyproject.toml`、`uv.lock`、`requirements`）、其他源码（`src/semver` 下除 `version.py` 外）、其他测试文件、其他文档。
- 未新增 skip/xfail、未放松既有断言、未删除既有用例、未使用真实外部服务。
- `.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/` 均为 Ariadne 工作流/框架产物，不在候选业务变更范围内。
- 本轮纯复核：`diff.txt` 与前一轮（attempt 0004）累计差异一致，无新增代码改动。

## 二、四方面一致性核对（R10 → A11）

### 1. 实现改动

- 非 `slice` 下标经 `operator.index(index)` 归一化为 `int`，再转 `slice(index, index + 1)`（`int` 仍走原 `isinstance(index, int)` 路径，`bool` 因是 `int` 子类而保持视作 `int`）。✓（R1/R3/R8）
- `slice` 的 `start`/`stop` 非 `None` 时用 `operator.index` 归一化，`step` 原样保留，`None` 缺省起止与单元素返回规则不变。✓（R6）
- 归一化后的负直接索引与负切片 `start`/`stop` 抛 `IndexError('Version index cannot be negative')`；负 `step` 仍允许。✓（R2）
- 仅实现 `__int__`（无 `__index__`）的对象、`str`/`float` 等非索引类型及 `None` 直接下标，由 `operator.index` 天然抛 `TypeError`，不采纳 `__int__()` 结果。✓（R7/R8）

### 2. 边界行为

- `__index__` 对象下标与整数下标等价（合法 0..4）、`__index__` 负整数抛 `IndexError`、越界抛 `IndexError('Version part undefined')`。✓（A1/A2/A3）
- 切片 `start`/`stop` 的 `__index__` 对象与等价整数 slice 一致（正范围/None 缺省/正负 step/单元素标量）。✓（A7）
- 切片负边界抛 `IndexError`；`__int__`-only 与 `str`/`float` 直接下标或切片起止抛 `TypeError`。✓（A8/A9）

### 3. 回归测试（`tests/test_index.py`）

- `test_version_info_should_be_accessed_with_index_protocol_object`：合法 0..4 与 `index.__index__()` 等价。
- `test_version_info_should_throw_index_error_when_negative_index_protocol_object` / `...undefined`：负整数 `IndexError`、越界 `IndexError('Version part undefined')`。
- `test_version_info_should_be_accessed_with_slice_index_protocol_object`：切片 `start`/`stop` `__index__` 与等价整数 slice 一致（含 None 缺省、正负 step、单元素）。
- `test_version_info_should_throw_index_error_when_slice_index_protocol_object_negative`：切片负边界 `IndexError`。
- `test_version_info_should_throw_type_error_when_int_only_object` / `..._int_only_slice_bound`：`__int__`-only 对象抛 `TypeError`。
- `test_version_info_should_throw_type_error_when_non_index_type` / `..._non_index_slice_bound`：`str`/`float`/`None` 抛 `TypeError`。
- `test_version_info_should_treat_bool_as_int`：`bool` 仍视作 `int`。

新增回归全部使用纯 Python 类、完全本地、自包含；未引入依赖、未跳过/削弱既有用例、未使用真实外部服务。✓

### 4. 用户可见说明（docstring + 索引文档 + changelog）

三类必需说明均已覆盖并与实现一致：

1. 实现 `__index__` 的对象与普通整数下标等价（`ver[obj]` 等价 `ver[obj.__index__()]`）——docstring `ver[Idx(1)]` → `4`、文档 `ver[Idx(1)]` → `3`。✓
2. 切片 `start`/`stop` 边界支持 `__index__`，`step` 语义与 `None`/缺省起止规则不变。✓
3. 负的直接索引与负切片边界仍被拒绝并抛 `IndexError`（docstring `ver[-1]`/`ver[-2:]`、文档 `ver[-1]`/`ver[-1:]`）。✓

另以 `:raises TypeError:`（docstring）与文档说明补充 `__int__`-only 与非索引类型抛 `TypeError` 的反向边界，与 R7/R8 一致，仅描述行为、不新增功能。`changelog.d/+index-protocol.feature.rst` 新闻片段与上述行为一致。✓

## 三、无 gratuitous 改动

- `src/semver/version.py` 除 `import operator` 与 `__getitem__`（docstring + 函数体）外无其他改动；docstring 内仅顺带修正原「`If the part  requested`」双空格为单空格，属被编辑行内的无关紧要空白修正，不影响语义。
- `tests/test_index.py` 仅在文件末尾新增辅助类与用例，未改动既有测试。
- `docs/usage/access-parts-through-index.rst` 仅替换负索引标题并新增说明与例子。
- 无其它源码/依赖/测试/文档变动。

## 快照

- `source_snapshot`：`a240665d2ad1fda8dfdf48a6fdf51fd286bc6d695b5a342b4198abd3431306c1`（本次重算，与实现记录一致，无漂移）
- `test_snapshot`：`4058f7d74fe877a33dd182f96b76122abc454844ef4e71ccf17fb71e18e981d4`
- `review_snapshot`：`b577ac55c47d6b4559ccbdbcb3bb3f127c68b119df0e6a375c3e541e4f1e716c`
- `baseline_snapshot`：`6a9be36c1cf50840b0f4fdfa71fe93f9484b4cef75072d1cc221d29f1c763e45`（git HEAD `59ce8b03`）
