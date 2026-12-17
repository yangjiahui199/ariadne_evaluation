# rule_review 报告（attempt 0005）

## 结论：passed

## 基线
- review_baseline_snapshot: 6a9be36c1cf50840b0f4fdfa71fe93f9484b4cef75072d1cc221d29f1c763e45（generated 2026-11-28T10:44:26Z）

## 当前 review 快照
- review_snapshot: ad006f5aa5984c4774b9cc7cd98a6b18985296e86bedd1af9e4b105647e256d9（generated 2026-11-28T12:07:46Z）

## 差异（manifest 对比基线）
- 新增：changelog.d/511.feature.rst
- 删除：无
- 修改：
  - docs/usage/access-parts-through-index.rst
  - src/semver/version.py
  - tests/test_index.py

## 规则核对
- 允许范围（plan protected_paths）：src/semver/version.py、tests/test_index.py、changelog.d/、CHANGELOG.rst、docs/usage/access-parts-through-index.rst。
- 全部变化均在允许范围内；pyproject.toml、uv.lock、tests/test_compare.py 及无关模块均未改动。

## 本轮「更新用户可见的说明」语义核对（REQ-11 / AC-18 / AC-19 / AC-20 / AC-21）
- `src/semver/version.py` 的 `__getitem__` docstring 新增：
  1. `IntEnum`（实现 `__index__`）单元素索引与等价 int 结果一致（AC-18）；
  2. slice 起点/终点同样支持 `__index__`，且保留 step 与缺省起止（AC-19）；
  3. 负位置（直接索引或切片边界解析为负数）抛 `IndexError("Version index cannot be negative")`（AC-20）。
- `docs/usage/access-parts-through-index.rst` 与 `changelog.d/511.feature.rst` 含同等用户可见说明。
- 本轮仅更新说明，未改变 `__getitem__` 行为（AC-21）；实现仍使用 `operator.index()`（`__index__` 协议）归一化单元素索引与 slice 起点/终点，不退化为 `int()`/`__int__`，对仅有 `__int__` 的对象及其他非索引类型（str/float/None）继续抛 TypeError。
- `tests/test_index.py` 无 `pytest.skip`/`xfail` 或条件跳过，未改弱既有断言，未引入真实外部服务。

## docstring doctest 核验
- 以正确 `semver` 全局运行 `doctest`（ELLIPSIS）：attempted=36, failed=0；其中 `__getitem__` 的 7 个示例全部通过。
