# rule_review 报告（attempt 0006）

## 结论：passed

## 基线
- review_baseline_snapshot: 6a9be36c1cf50840b0f4fdfa71fe93f9484b4cef75072d1cc221d29f1c763e45（generated 2026-11-28T10:44:26Z）

## 当前 review 快照
- review_snapshot: ad006f5aa5984c4774b9cc7cd98a6b18985296e86bedd1af9e4b105647e256d9（本轮重新计算 generated 2026-11-28T12:28:58Z）

## 差异（manifest 对比基线）
- 新增：changelog.d/511.feature.rst
- 删除：无
- 修改：
  - docs/usage/access-parts-through-index.rst
  - src/semver/version.py
  - tests/test_index.py

## 规则核对（REQ-4 / AC-7）
- 允许范围（plan protected_paths）：src/semver/version.py、tests/test_index.py、changelog.d/、CHANGELOG.rst、docs/usage/access-parts-through-index.rst。
- 全部变化均在允许范围内；pyproject.toml、uv.lock、tests/test_compare.py 及无关模块均未改动。

## 本轮「复核累计交付」语义核对（REQ-12 / AC-22 / AC-23 / AC-24）
- `src/semver/version.py` 的 `__getitem__`：
  - 非 slice 索引用 `operator.index()` 归一化为 int 后转 `slice(index, index+1)`；
  - slice 索引对非 None 的 start/stop 用 `operator.index()` 归一化，保留 `step` 与 None 缺省起止；
  - 归一化后 start/stop 为负时抛 `IndexError("Version index cannot be negative")`；
  - 越界（无结果）抛 `IndexError("Version part undefined")`；
  - 仅实现 `__int__` 的对象及其他非索引类型（str/float/None）经 `operator.index()` 抛 TypeError，实现未退化为 `int()`/`__int__`。
- `tests/test_index.py` 覆盖：
  - `IndexType`（实现 `__index__`）单元素：正位置、等价 int、负位置、越界；
  - slice 起点/终点 `IndexType`：两侧/仅起点/仅终点/缺省起止组合/步长/负步长/单元素返回规则/负起点终点；
  - `IntOnly`（仅 `__int__`）/ str / float / None 的单元素与 slice 边界 TypeError。
- 说明一致性：`__getitem__` docstring、`docs/usage/access-parts-through-index.rst`、`changelog.d/511.feature.rst` 均说明 `__index__` 等价 int、slice 起点/终点支持 `__index__`、负位置拒绝、非索引类型 TypeError。
- 无 `pytest.skip`/`xfail` 或条件跳过，未改弱既有断言，未引入真实外部服务。
- 未发现缺陷，本轮未新增功能或改动。

## docstring doctest 核验
- 以正确 `semver` 全局运行 `__getitem__` docstring 的 7 个示例（doctest + ELLIPSIS），全部通过。
