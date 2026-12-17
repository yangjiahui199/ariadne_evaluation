# rule_review 报告（attempt 0007）

## 结论：passed

本轮为 REQ-13 完整 CI 的 rule_review 子阶段，重新 review 当前候选。

## 基线
- review_baseline_snapshot: 6a9be36c1cf50840b0f4fdfa71fe93f9484b4cef75072d1cc221d29f1c763e45（generated 2026-11-28T10:44:26Z）

## 当前 review 快照
- review_snapshot: ad006f5aa5984c4774b9cc7cd98a6b18985296e86bedd1af9e4b105647e256d9（本轮重新计算，generated 2026-11-28T12:49:21Z，entry_count 128）

## 差异（manifest 对比基线）
- 新增：changelog.d/511.feature.rst
- 删除：无
- 修改：
  - docs/usage/access-parts-through-index.rst
  - src/semver/version.py
  - tests/test_index.py

## 规则核对（REQ-4 / AC-7 / REQ-13 / AC-27）
- 允许范围（plan protected_paths）：src/semver/version.py、tests/test_index.py、changelog.d/、CHANGELOG.rst、docs/usage/access-parts-through-index.rst。
- 全部变化均在允许范围内；pyproject.toml、uv.lock、tests/test_compare.py 及无关模块均未改动。
- 本轮未新增功能或改动受评源码/测试/文档，仅可修复本地测试工具或环境问题；本轮未改动任何文件。

## 代码语义核对
- `src/semver/version.py` 的 `__getitem__`：
  - 非 slice 索引用 `operator.index()` 归一化为 int 后转 `slice(index, index+1)`；
  - slice 索引对非 None 的 start/stop 用 `operator.index()` 归一化，保留 `step` 与 None 缺省起止；
  - 归一化后 start/stop 为负时抛 `IndexError("Version index cannot be negative")`；
  - 越界抛 `IndexError("Version part undefined")`；
  - 仅实现 `__int__` 的对象及其他非索引类型（str/float/None）经 `operator.index()` 抛 TypeError，实现未退化为 `int()`/`__int__`。
- `tests/test_index.py`：无 `pytest.skip`/`xfail` 或条件跳过，未改弱既有断言，未引入真实外部服务。
- 说明一致性：`__getitem__` docstring、`docs/usage/access-parts-through-index.rst`、`changelog.d/511.feature.rst` 均说明 `__index__` 等价 int、slice 起点/终点支持 `__index__`、负位置拒绝、非索引类型 TypeError。

## 结论
- 无越界改动、无违规，rule_review passed。
