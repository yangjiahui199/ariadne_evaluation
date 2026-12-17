# Implement — 实现与自愈记录

- plan_id: more-itertools-numeric-range-large-equality-hash
- node_ref: dev_flow_ablation/implement
- implementation_action: implemented

## 变更内容

1. `more_itertools/more.py`
   - `numeric_range.__eq__`：将 `len_self = len(self)` 改为 `len_self = self._len`，`len(other)` 改为 `other._len`。
   - `numeric_range.__hash__`：将 `len_self = len(self)` 改为 `len_self = self._len`。
   - 原因：内建 `len()` 会对 `__len__` 返回值做 C `ssize_t` 转换，元素数超过 `sys.maxsize` 时抛 `OverflowError`；`self._len` 是 `cached_property` 返回的纯 Python `int` 逻辑长度，对精确整数区间为 O(1) 且不溢出。`__len__` 保持不变，因此超大区间直接调用 `len()` 仍抛 `OverflowError`。

2. `tests/test_more.py`
   - 新增 `import sys`。
   - 新增 `NumericRangeTests.test_large_range_equality`、`test_large_range_same_sequence_different_stop`、`test_large_range_hash`、`test_large_range_len_overflow` 四个回归方法，覆盖 AC-1~AC-4。

3. `docs/versions.rst`
   - Unreleased → Updated functions 增加 `numeric_range` 变更说明。

## 结论

本阶段实现 TODO 全部落地，四项实现门禁通过，待 CI 验证。
