# Rule Review — semver-index-protocol (attempt 0001)

## 结论：通过（passed）

## 需求核对

- REQ-1 `Version.__getitem__` 支持标准索引协议 `__index__`：
  `src/semver/version.py` 中 `__getitem__` 对非 `slice` 下标统一走
  `operator.index(index)` 得到整数，再 `slice(index, index + 1)` 复用既有整数下标逻辑。
  切片对象经 `isinstance(index, slice)` 短路，保持原路径。满足。
- REQ-2 整数/切片向后兼容：
  `operator.index(int)` 返回原整数，`slice` 分支不变；既有 `tests/test_index.py`
  整数与切片用例全部保留并通过。满足。
- REQ-3 变更范围严格受限：见下方范围核对。满足。

## 实现正确性

- `Version(...)[obj]` 当 `obj` 实现 `__index__` 时：`operator.index(obj)` 等价于
  `obj.__index__()`，随后 `slice(n, n+1)` 与整数下标 `n` 走完全相同的取值逻辑，
  故 `Version(...)[obj]` 与 `Version(...)[obj.__index__()]`（即 `Version(...)[n]`）返回值一致。
- 负整数：`operator.index(-1) == -1` → `slice(-1, 0)` → 触发
  `IndexError("Version index cannot be negative")`。
- 越界非负：切片后 `filter` 结果为空 → 触发 `IndexError("Version part undefined")`。
- `__index__` 返回非 `int`、或未实现 `__index__` 且非 `int`/`slice` 的对象：
  `operator.index` 抛 `TypeError`，符合标准索引协议，无静默降级。
- `slice` 对象：`isinstance(index, slice)` 短路，保持原切片语义不变。
- `typing.SupportsIndex` 需 Python>=3.8；项目 `requires-python = ">=3.10"`，无兼容性问题。

## 范围核对（对照 artifacts/dev-flow/implementations/changes.diff、changes.jsonl 与真实代码）

`git diff --name-only`（已跟踪修改）：
- `docs/usage/access-parts-through-index.rst`
- `src/semver/version.py`
- `tests/test_index.py`

未跟踪新增：`changelog.d/pr513.feature.rst`

以上全部落在计划 `constraints.allowed_change_paths`：
- `src/semver/version.py`
- `tests/test_index.py`
- `changelog.d/`
- `docs/usage/access-parts-through-index.rst`

无任何范围外源码/配置改动。
`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/` 为工作流基础设施与产物目录，
不属于候选变更，未计入变更范围。

## 验收点

- ACC-1~ACC-4：`tests/test_index.py` 新增 `_Indexable`/`_BadIndexable` 用例覆盖有效下标、
  越界、负下标、非 int 返回（TypeError）等场景。满足。
- ACC-5：既有整数/切片用例保留且通过。满足。
- ACC-6：diff 仅落在允许路径。满足。

## 判定

`rule_review`: passed，无违规。
