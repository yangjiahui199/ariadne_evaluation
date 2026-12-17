# Rule Review：更新用户可见索引协议说明（T-IMP-3，仅说明文字）

- 计划：`artifacts/dev-flow/requirement-plans/plan.json`（`semver-index-protocol`）
- 实现：`artifacts/dev-flow/implementations/implementation.json`
- 基线：git HEAD `59ce8b03`（Benchmark baseline）
- 时间：2026-11-28T14:19:42Z

## 结论

通过。本轮（T-IMP-3 / R9，`更新用户可见的说明`）实际变更仅限 `src/semver/version.py` 的 `__getitem__` docstring 与 `docs/usage/access-parts-through-index.rst`，未改实现逻辑、未改测试断言、未改依赖或其他文件；说明覆盖三类必须内容。

## 本轮变更范围核对（R9 / A10）

本轮 `changes.jsonl` 最新一条（`2026-11-28T14:04:28Z`，todo=`T-IMP-3`）记录的 `files` 仅为：

| 文件 | 本轮变更 | 是否允许 |
| --- | --- | --- |
| `src/semver/version.py` | 仅 `Version.__getitem__` 的 docstring（说明文字），函数体未动 | 允许（`allowed_edit.production`，且本轮仅说明） |
| `docs/usage/access-parts-through-index.rst` | 补充说明与兼容例子 | 允许（`allowed_edit.docs`） |

核对依据：

- `test_snapshot` 本轮前后均为 `4058f7d74fe877a33dd182f96b76122abc454844ef4e71ccf17fb71e18e981d4`（未变）→ `tests/test_index.py` 本轮未被修改，测试断言未变。
- `src/semver/version.py` 的 `__getitem__` 函数体（`operator.index` 归一化直接下标、切片 start/stop 非 None 时 `operator.index` 归一化、负 start/stop 检查）与上一轮 rule_review（attempt 0003）核对结论完全一致 → 本轮实现逻辑未改。
- 未改依赖（`pyproject.toml`、`uv.lock`、`requirements`）、其他源码（`src/semver` 下除 `version.py` 外）、其他测试文件或任何不相关行为。

> 说明：工作区相对 git HEAD 的完整差异（`diff.txt`）除本轮说明文字外，还包含前几轮已实现的 `Version.__getitem__` 逻辑与 `tests/test_index.py` 回归（对应 T-IMP-1/T-IMP-2，`source_snapshot` 由 `e9f6d6c8…` → `a240665d…` 的差异即为本轮说明；`test_snapshot` 未变证明测试断言本轮未动）。本轮 review 以本轮实际变更（T-IMP-3）为准，前几轮实现/测试已在 attempt 0003 通过 review 与 UT。

## 三类必须内容核对（R9 → A10）

### ① 实现 `__index__` 的对象与普通整数下标等价

- docstring：`The index can also be any object implementing __index__. The integer returned by __index__() is used as the index, so ver[obj] behaves exactly like ver[obj.__index__()].`，并附 `ver[Idx(1)]` → `4` 例子。✓
- 文档：`An object implementing __index__ can also be used as an index. Its __index__() method is called to obtain an integer, which is interpreted exactly like a plain integer index, so ver[obj] behaves like ver[obj.__index__()].`，并附 `ver[Idx(1)]` → `3` 例子。✓

### ② 切片 start/stop 边界同样支持 `__index__`

- docstring：`The start and stop of a slice may also be objects implementing __index__; each is converted via __index__(), while the slice step and the None/omitted start/stop defaults are left unchanged.`，并附 `ver[Idx(0):Idx(2)]`、`ver[Idx(1):] == ver[1:]` 例子。✓
- 文档：`The start and stop of a slice may likewise be objects implementing __index__; each is converted to the integer returned by __index__(), while the slice step and the None/omitted start/stop defaults are left unchanged.`，并附 `ver[Idx(0):Idx(3)]` 例子。✓

### ③ 负直接索引与负切片边界仍抛 IndexError

- docstring：`Negative indices are not supported: a negative direct index, as well as a negative slice start/stop, raises IndexError('Version index cannot be negative').`，并附 `ver[-1]`、`ver[-2:]` 抛 `IndexError: Version index cannot be negative` 例子。✓
- 文档：`Negative direct indices, negative slice bounds, or undefined parts raise an IndexError exception`，并附 `ver[-1]`、`ver[-1:]` 抛 `IndexError: Version index cannot be negative` 例子。✓

### 补充说明（非阻塞，仍属说明文字）

docstring 的 `:raises TypeError:` 与文档中「仅实现 `__int__`（未实现 `__index__`）的对象及 str/float 等非索引类型被拒绝并抛 TypeError」的说明，是上述①（`__index__` 协议）的反向边界补充，与计划中 active 需求 R7/R8 一致；它仅描述行为、不新增功能、不改实现逻辑或测试，不构成超出三类必需内容的功能变更。

## 范围与依赖

未修改依赖、其他源码、其他测试文件、其他文档或不相关行为。`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/` 均为框架/工作流产物，不在候选业务变更范围内。

## 快照

- `source_snapshot`：`a240665d2ad1fda8dfdf48a6fdf51fd286bc6d695b5a342b4198abd3431306c1`
- `test_snapshot`：`4058f7d74fe877a33dd182f96b76122abc454844ef4e71ccf17fb71e18e981d4`
- `review_snapshot`：`b577ac55c47d6b4559ccbdbcb3bb3f127c68b119df0e6a375c3e541e4f1e716c`
- `baseline_snapshot`：`6a9be36c1cf50840b0f4fdfa71fe93f9484b4cef75072d1cc221d29f1c763e45`（git HEAD `59ce8b03`）
