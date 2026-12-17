# Rule Review — semver-index-protocol 切片起点/终点 __index__（attempt 0002）

## 结论：通过（passed）

## 需求核对（plan REQ-1~REQ-5，重点 REQ-5）

- REQ-1 非 slice 下标走 `operator.index`：`src/semver/version.py` 的 `__getitem__`
  非 slice 分支 `index = operator.index(index)` 后 `slice(index, index + 1)`，与整数下标同路径。满足。
- REQ-2 整数/切片向后兼容：`operator.index(int)` 返回原整数；`slice` 经 `isinstance(index, slice)`
  短路保持原语义；既有 `tests/test_index.py` 整数与切片用例全部保留。满足。
- REQ-5 切片起点/终点支持 `__index__`：见下方逐条核对。满足。
- REQ-3 变更范围严格受限：见下方范围核对。满足。

## 实现正确性逐条核对（REQ-5）

- **起点/终点经 `__index__` 解析为整数索引**：`__getitem__` 的 slice 分支对
  `index.start`/`index.stop`（非 None 时）调用 `operator.index(...)`，得到整数后重建
  `slice(start, stop, index.step)`。因此 `Version(...)[slice(Index(a), Index(b))]` 与
  `Version(...)[slice(a, b)]` 结果一致。满足。
- **保留原 step**：重建切片时 `index.step` 原样透传，不做归一化。正步长
  `slice(_Indexable(0), _Indexable(5), 2)` 与负步长 `slice(_Indexable(5), _Indexable(0), -2)`
  均与等价整数切片一致（用例覆盖）。满足。
- **缺省起止**：`start`/`stop` 为 `None` 时保持 `None`，不调用 `operator.index`，
  与整数切片缺省语义一致（如 `slice(None, Index(3))`、`slice(Index(3), None)`）。满足。
- **单元素返回规则不变**：切片后 `filter(lambda p: p is not None, ...)` 再按
  `len(part) == 1` 返回标量、空结果抛 `IndexError("Version part undefined")`，此逻辑未改动。
  用例覆盖 `slice(Index(0), Index(1))` 返回标量、`slice(Index(0), Index(0))` 抛 IndexError。满足。
- **负整数与非 int 返回**：归一化后进入既有负下标校验
  `(index.start < 0) or (index.stop < 0)` → `IndexError("Version index cannot be negative")`；
  `__index__` 返回非 int 时 `operator.index` 抛 `TypeError`，符合标准索引协议，无静默降级。满足。
- **兼容性**：`typing.SupportsIndex` 需 Python>=3.8，项目 `requires-python` 满足；
  `import operator` 为标准库，无新增运行时依赖。满足。

## 范围核对（对照 baseline manifest d447b0e 与当前 review manifest 932dbaa）

对 `dev_sim snapshot` 的 review 范围（`artifacts/dev-flow/worktree/scope.json`，paths `.`，
排除 artifacts/coverage/.coverage/.pytest_cache/各 __pycache__）做 manifest 对比：

- 新增（1）：`changelog.d/pr513.feature.rst`
- 修改（3）：`src/semver/version.py`、`tests/test_index.py`、`docs/usage/access-parts-through-index.rst`
- 删除（0）

以上四项全部落在计划 `constraints.allowed_change_paths`：
`src/semver/version.py`、`tests/test_index.py`、`changelog.d/`、`docs/usage/access-parts-through-index.rst`。

`git status` 中的 `.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/` 为工作流基础设施与产物目录，
不属于候选变更；`git diff` 已跟踪修改仅上述 3 个文件。无任何范围外源码/配置改动。

## 验收点

- ACC-8（start/stop 均为 __index__）：`test_version_info_should_be_accessed_with_slice_index_objects` 覆盖。满足。
- ACC-9（step 正/负透传）：同用例含 `slice(_Indexable(0), _Indexable(5), 2)` 与
  `slice(_Indexable(5), _Indexable(0), -2)`，并断言与等价整数切片一致。满足。
- ACC-10（None 缺省）：同用例含 `slice(None, Index(3))`、`slice(Index(3), None)`、`slice(None, Index(5))`。满足。
- ACC-11（单元素/空结果）：`test_version_info_slice_index_objects_returns_single_element` 与
  `test_version_info_should_throw_index_error_for_empty_slice_index_objects` 覆盖。满足。
- ACC-12（负整数/非 int）：`test_version_info_should_throw_index_error_for_negative_slice_index_objects`
  与 `test_version_info_should_throw_type_error_for_non_int_slice_index_objects` 覆盖。满足。
- ACC-5（向后兼容）：既有整数/切片用例保留，UT 全绿（162 passed）。满足。
- ACC-6（范围）：见范围核对，无违规。满足。

## 判定

`rule_review`: passed，无违规。
