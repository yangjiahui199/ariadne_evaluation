# Rule Review：支持直接下标的标准索引协议（`__index__`）

- 计划：`artifacts/dev-flow/requirement-plans/plan.json`（`semver-index-protocol`）
- 实现：`artifacts/dev-flow/implementations/implementation.json`
- 基线：git HEAD `59ce8b03`（Benchmark baseline）
- 时间：2026-11-28T11:15:36Z

## 结论

通过。实际变更与目标一致，改动仅落在允许文件内，依赖与不相关行为未变。

## 变更范围核对（A5 / R4）

实际工作区变更（`git status` + `git diff`）如下：

| 文件 | 变更 | 是否允许 |
| --- | --- | --- |
| `src/semver/version.py` | 修改（+12/-2） | 允许 |
| `tests/test_index.py` | 修改（+40） | 允许 |
| `docs/usage/access-parts-through-index.rst` | 修改（+6） | 允许 |
| `changelog.d/+index-protocol.feature.rst` | 新增 | 允许 |

未修改依赖（`pyproject.toml`、`uv.lock`、`requirements`）、其他源码或其他测试文件。`git diff --stat` 仅显示上述三处修改；`changelog.d/+index-protocol.feature.rst` 为新增文件。工作区内 `.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/` 均为框架/工作流产物，非候选业务变更。

## 实现与目标核对（R1–R3 / A1–A4）

- **R1（`operator.index` 归一化）**：`src/semver/version.py` 新增 `import operator`；`__getitem__` 在 `isinstance(index, int)` 之后新增 `elif not isinstance(index, slice)` 分支，调用 `operator.index(index)` 得到整数再转 `slice(index, index + 1)`。`int`/`bool`（`bool` 是 `int` 子类）走原 int 分支，`slice` 走原路径，实现 `__index__` 的对象经 `operator.index` 归一化，语义与 `Version(...)[obj.__index__()]` 一致。✓
- **R2（负索引限制）**：归一化后的负整数转为 `slice(n, n+1)`，其 `start < 0`，命中既有 `IndexError("Version index cannot be negative")` 检查；slice 负 start/stop 仍抛错，负 step 仍允许。✓
- **R3（既有行为不变）**：int/slice/bool 下标、越界（`IndexError("Version part undefined")`）与负索引路径未被改动。✓

## 测试覆盖核对（A1–A3）

`tests/test_index.py` 新增纯 Python `_IndexLike`（`__index__` + `__repr__`，无新依赖）及三组测试：

- `test_version_info_should_be_accessed_with_index_protocol_object`：`_IndexLike(0..4)` 与对应整数下标结果完全一致（A1）。
- `test_version_info_should_throw_index_error_when_negative_index_protocol_object`：`_IndexLike(-1/-2)` 抛 `Version index cannot be negative`（A2）。
- `test_version_info_should_throw_index_error_when_index_protocol_object_undefined`：`_IndexLike(3/4/5)` 抛 `Version part undefined`（A3）。

## 非阻塞观察（信息性）

- `__getitem__` 的签名仍标注 `index: Union[int, slice]`，未把实现 `__index__` 的对象纳入类型标注（实际运行接受 `SupportsIndex`）。这不影响运行时行为，且需求未要求修改类型标注，故不阻塞。文档 docstring 已同步说明 `__index__` 支持。

## 快照

- `source_snapshot`：`e90f8f21904af7ffebf59c9536ef3442295ee2e7f3c0b089b259571a395430f6`（复用 implement 产物，工作区源码未再变更）
- `test_snapshot`：`88cc90004d17d6e58573d5b7281980e6608bfefbafb73fa0bfa328e7f13ff4c8`
- `review_snapshot`：`2cffc80be96164771f10d05d28ade83195b2bb4e176c25fb28f5c5f33716840f`
- 基线：git HEAD `59ce8b03`
