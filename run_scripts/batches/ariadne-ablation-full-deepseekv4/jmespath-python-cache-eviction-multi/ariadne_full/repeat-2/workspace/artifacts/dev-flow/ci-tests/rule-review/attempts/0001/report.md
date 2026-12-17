# rule_review 报告（attempts/0001）

## 审查范围

对当前工作树相对基线 `0f939d14` 的实际变更做本地 review，仅涉及允许目录：

- `jmespath/parser.py`
- `tests/test_parser.py`
- `CHANGELOG.rst`

`git status` 仅这三个文件被修改，无其他源码/测试/构建配置改动，符合 REQ-5 / AC-5.1。

## 实际差异摘要

1. `jmespath/parser.py`
   - 移除未使用的 `import random`。
   - `_free_cache_entries()` 由 `del self._CACHE[oldest_key]` 改为 `self._CACHE.pop(oldest_key, None)`，并补充注释。
2. `tests/test_parser.py`
   - `TestParserCaching` 新增 3 个回归测试：
     - `test_cache_is_bounded_at_max_size`
     - `test_cache_evicts_oldest_entry_in_fifo_order`
     - `test_cache_hit_does_not_reorder_entries`
3. `CHANGELOG.rst`
   - 新增 `Unreleased` 节，记录 FIFO 单条目淘汰。

## 逐项审查结论

| 审查项 | 结论 | 依据 |
| --- | --- | --- |
| FIFO 淘汰 | 通过 | `_free_cache_entries()` 使用 `oldest_key = next(iter(self._CACHE))`，Python 3.7+ dict 保证插入序，`next(iter(...))` 即最早插入键；`parse()` 仅在 `len(_CACHE) > _MAX_SIZE` 时调用一次，删除该最早键。AC-2.1 / AC-2.3 |
| 默认上限保持 512 | 通过 | `_MAX_SIZE = 512` 未改动；触发条件 `len(_CACHE) > _MAX_SIZE` 未改动；未引入 `clear()`/批量删除，整体清空仅由公开 `purge()` 触发。AC-1.1 / AC-1.2 / AC-2.2 |
| 命中不改序 | 通过 | `parse()` 命中时 `cached = self._CACHE.get(expression)`，非 None 即直接 `return cached`，不删除/不重插/不移动；淘汰顺序保持纯 FIFO。AC-3.1 |
| 仅淘汰最早一项 | 通过 | 每次超限调用 `_free_cache_entries()` 仅 `pop` 一个键；插入新结果后超限恰好回落到 `<= 512`。AC-2.1 |
| 并发淘汰安全 | 通过 | `pop(oldest_key, None)` 以默认值避免并发已淘汰同键时抛 `KeyError`；淘汰仅属优化，异常不从 `parse()` 逃逸，同一表达式命中或重解析结果等价（既有 `test_compile_lots_of_expressions` 与 `test_thread_safety_of_cache` 覆盖）。AC-4.2 / AC-4.3 |
| 移除 import random | 通过 | 当前 `jmespath/parser.py` 全文无 `random` 引用（grep 确认），移除安全，不影响行为。 |
| 变更范围 | 通过 | 仅三个允许文件改动；`setup.py` / `pyproject.toml` / `requirements*.txt` / `tox.ini` 与其他模块无改动。AC-5.1 |
| 回归测试正确性 | 通过 | 新测试用 `try/finally` 恢复 `_MAX_SIZE` 并 `purge()`；`test_cache_is_bounded_at_max_size` 断言 `_MAX_SIZE == 512` 且解析 `_MAX_SIZE + 100` 后缓存长度等于 512；`test_cache_evicts_oldest_entry_in_fifo_order` 断言 `[a,b,c] -> [b,c,d] -> [c,d,e]`；`test_cache_hit_does_not_reorder_entries` 断言命中 `a/b` 后顺序不变且 `a` 仍为下一淘汰项。 |

## 结论

缓存淘汰逻辑符合 FIFO、默认上限保持 512、命中不调整顺序、每次仅淘汰最早一项，且并发下不会因淘汰竞争抛出异常。rule_review **passed**。

## 快照

- baseline_snapshot（HEAD `0f939d14` 三文件）：`cfa86db437e297d706fd7913bff0bdd836810500deffddc1688d974109fe8983`
- review_snapshot（当前工作树三文件）：`62f62ac328a16800bae98b1b2a8187db1425b420e943dae9b49e803d8db4fe5d`
- snapshot_generated_at：`2026-12-05T10:49:06Z`
