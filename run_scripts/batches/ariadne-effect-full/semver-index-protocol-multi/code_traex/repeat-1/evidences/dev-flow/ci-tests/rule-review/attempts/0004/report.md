# rule_review 报告（attempt 0004）

## 结论：passed

## 基线
- review_baseline_snapshot: 6a9be36c1cf50840b0f4fdfa71fe93f9484b4cef75072d1cc221d29f1c763e45（generated 2026-11-28T10:44:26Z）

## 当前 review 快照
- review_snapshot: e39764ac83611782c1dea702aafa2a877c7d4bf8e01404776898c21d616f55b7（generated 2026-11-28T11:50:49Z）

## 差异（manifest 对比基线）
- 新增：changelog.d/511.feature.rst
- 删除：无
- 修改：
  - docs/usage/access-parts-through-index.rst
  - src/semver/version.py
  - tests/test_index.py

## 规则核对
- 允许范围：src/semver/version.py、tests/test_index.py、相关 changelog 或索引文档（docs/usage/access-parts-through-index.rst、changelog.d/511.feature.rst）。
- 全部变化均在允许范围内；pyproject.toml、uv.lock、tests/test_compare.py 及无关模块均未改动。

## 代码语义核对
- `src/semver/version.py`：新增 `import operator`；`__getitem__` 对非 slice 索引用 `operator.index()` 归一化为 int 并转为 `slice(index, index+1)`；对 slice 的 `start`/`stop`（非 None）用 `operator.index()` 归一化，保留原 `step` 与 None 缺省起止；随后统一对 `start`/`stop` 做负值判断抛 `IndexError("Version index cannot be negative")`，沿用 `to_tuple()[index]` 与单元素返回规则。保持 `operator.index()` 不退化为 `int()`/`__int__`，从而对仅有 `__int__` 的对象及其他非索引类型抛 TypeError。
- `tests/test_index.py`：新增 `IndexType`（`__index__` 单元素与 slice 起点/终点）与 `IntOnly`（仅 `__int__`）回归，覆盖自定义索引、切片（slice 起点/终点 `__index__`）以及仅实现 `__int__` 的错误输入（REQ-10/AC-17）；文件内无 `pytest.skip`/`xfail` 或条件跳过，未改弱既有断言，未引入真实外部服务。
