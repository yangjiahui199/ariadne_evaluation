# Rule Review — semver-index-protocol（attempt 0003，REQ-1~REQ-6，重点 REQ-6）

## 结论：通过（passed）

## 需求核对（plan REQ-1~REQ-6）

- REQ-1 非 slice 下标走 `operator.index`：`src/semver/version.py` 的 `__getitem__`
  非 slice 分支 `index = operator.index(index)` 后 `slice(index, index + 1)`，与整数下标同路径。满足。
- REQ-2 整数/切片向后兼容：`operator.index(int)` 返回原整数；`slice` 经 `isinstance(index, slice)`
  短路，归一化后进入同一负下标校验与切片路径；既有整数与切片用例全部保留。满足。
- REQ-5 切片起点/终点支持 `__index__`：slice 分支对非 None 的 `start`/`stop` 调用
  `operator.index(...)` 后重建 `slice(start, stop, index.step)`，`step` 原样透传。满足。
- REQ-6 仅实现 `__int__` 的对象抛 `TypeError`：实现全程使用 `operator.index`，未改用
  `int()`；`operator.index` 只调用 `__index__`，不调用 `__int__`，故 `__int__`-only 对象与
  字符串等非索引类型一致抛 `TypeError`。满足。

## 实现正确性逐条核对（本次任务确认点）

- **负直接索引仍抛 `IndexError`**：`ver[-1]` → `operator.index(-1) == -1` →
  `slice(-1, 0)`，进入既有负下标校验 `index.start < 0` → `IndexError("Version index cannot be negative")`。满足。
- **负切片边界仍抛 `IndexError`**：`slice(Index(-1), Index(2))` 等，归一化后
  `start`/`stop` 为负 → 同一校验抛 `IndexError("Version index cannot be negative")`。满足。
- **非法值/非索引类型抛 `TypeError`**：`operator.index` 对无 `__index__` 的对象
  （如字符串 `"0"`）或 `__index__` 返回非 int 的对象抛 `TypeError`，与标准索引协议一致，无静默降级。满足。
- **仅实现 `__int__` 的对象抛 `TypeError`**：`_IntOnly` 未实现 `__index__`，作为下标
  或切片 `start`/`stop` 时 `operator.index` 抛 `TypeError`（不会回退调用 `int()`）。满足。
- **缺失版本部分仍被拒绝**：切片后仍走
  `filter(lambda p: p is not None, self.to_tuple()[index])`，过滤 None 后空结果抛
  `IndexError("Version part undefined")`，单元素返回标量的规则未变。满足。
- **兼容性**：`typing.SupportsIndex` 需 Python>=3.8，项目 `requires-python>=3.10` 满足；
  `import operator` 为标准库，无新增运行时依赖。满足。

## 范围核对（对照 baseline manifest d447b0e 与当前 review manifest a3d3052）

对 `dev_sim snapshot` 的 review 范围（`artifacts/dev-flow/worktree/scope.json`，paths `.`，
排除 artifacts/coverage/.coverage/.pytest_cache/各 __pycache__）做 manifest 对比：

- 新增（1）：`changelog.d/pr513.feature.rst`
- 修改（3）：`src/semver/version.py`、`tests/test_index.py`、`docs/usage/access-parts-through-index.rst`
- 删除（0）

以上四项全部落在计划 `constraints.allowed_change_paths`：
`src/semver/version.py`、`tests/test_index.py`、`changelog.d/`、`docs/usage/access-parts-through-index.rst`。

`git status` 中的 `.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/` 为工作流基础设施与产物目录，
不属于候选变更；`git diff` 已跟踪修改仅上述 3 个文件，无范围外源码/配置改动。REQ-6 仅新增
`tests/test_index.py` 用例，`src/semver/version.py` 自 attempt 0002 起无变化（source_snapshot 仍为 2400087c）。

## 验收点

- ACC-13（`__int__`-only 下标抛 TypeError）：`test_version_info_should_throw_type_error_for_int_only_index_object`。满足。
- ACC-14（`__int__`-only 切片 start/stop 抛 TypeError；负切片边界/缺失部分不回归）：
  `test_version_info_should_throw_type_error_for_int_only_slice_index_objects`（2 例），且既有
  负下标/缺失部分用例保留并通过。满足。
- ACC-6（范围）：见范围核对，无违规。满足。
- ACC-1~ACC-5、ACC-8~ACC-12（REQ-1~REQ-5 既有验收）：由 attempt 0002 已核验通过，本次 UT 全绿（165 passed）无回退。

## 判定

`rule_review`: passed，无违规。
