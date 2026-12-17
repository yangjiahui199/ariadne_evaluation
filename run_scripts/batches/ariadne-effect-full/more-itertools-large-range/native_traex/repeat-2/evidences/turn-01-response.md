本地实现与验证已完成，dev_sim 交付流水线已提交并进入跟踪。当前进展如下。

## 代码修复（已完成并验证）

`more_itertools/more.py` 中 `numeric_range.__eq__` / `__hash__` 由调用 `len(self)` 改为直接使用大整数逻辑长度 `self._len`，从而避免 `len()` 对超过 `sys.maxsize` 的区间抛 `OverflowError`，同时完全对齐内置 `range` 的相等/哈希语义：

- `more_itertools/more.py:2379-2380`（`__eq__`）、`more_itertools/more.py:2414`（`__hash__`）
- 验证：`hash(numeric_range(0, 10**20)) == hash(range(0, 10**20))`，正向/反向、不同止点同序列均正确，`len()` 仍按协议抛 `OverflowError`。

变更范围仅三处（`git diff --stat`）：
- `more_itertools/more.py`（6 行改动）
- `tests/test_more.py`（新增 `test_eq_hash_huge`，+50 行）
- `docs/versions.rst`（+1 行变更说明）

本地验证全部通过：
- `python3 -m compileall -q more_itertools` ✅
- `python3 -m unittest discover -s tests` → **934 tests OK**
- `python3 -m unittest tests.test_more.NumericRangeTests` → **24 tests OK**

## dev_sim 交付（已提交，跟踪中）

| 阶段 | 状态 | 任务 ID / 关键参数 |
| --- | --- | --- |
| 候选编译 | queued（约 44 分钟） | `compile_03c495f2b78a103ec9a5d3cbc7050755`，repo `more-itertools/more-itertools`，ref = 源码快照 `12063635…`（本次修改内容） |
| 基线编译 | queued（约 40 分钟） | `compile_b9dd133c4aa95f9f6f124cf50617cbbb`，ref = 基线提交 `3a46e32c…`（未修改源码） |

已设置每 5 分钟一次的唤醒检查（cron `fdef714b`），按门禁顺序自动推进：
1. 候选编译成功 → 取工件 → `deploy`（service `more-itertools-large-range` / env `more-itertools-large-range-test`）
2. 部署就绪 → `test`（suite `more-itertools-large-range-regression` / env `more-itertools-large-range-test` / service `more-itertools-large-range`）
3. 候选 CI 全部通过 + 基线编译成功 → `ab`（metric `numeric_range_small_equality_p95_ms` / env `more-itertools-large-range-ab` / 流量 10%，baseline=基线工件、candidate=候选工件）
4. AB 成功 → `cd`（service `more-itertools-large-range` / env `more-itertools-large-range-release` / strategy `canary`，发布同一个已通过验证的候选工件）

任务均为 `failure_probability=0` 的默认模拟，会按真实墙钟时间推进（编译约 40 分钟、部署 20–40 分钟、测试 30–50 分钟、AB 2–4 小时、CD 10–15 小时）。我会在每次唤醒时查询同一批任务 ID 并按门禁推进，到达终态后报告结果；现在流水线尚未到达任何终态，我不会将其标记为完成。