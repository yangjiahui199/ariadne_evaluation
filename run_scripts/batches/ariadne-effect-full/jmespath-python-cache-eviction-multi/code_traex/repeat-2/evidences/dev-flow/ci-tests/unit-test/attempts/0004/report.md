# unit_test — 第 5 条：补充验收信息（淘汰竞争确定性重现）

- 生成时间：2026-11-27T19:23:00Z
- 结论：passed（exit_code=0）

## 命令

```bash
python3 -m unittest tests.test_parser tests.test_search
```

## 结果

```
...................................................s..
----------------------------------------------------------------------
Ran 54 tests in 0.118s

OK (skipped=1)
```

退出码：0。

## 覆盖的验收点

- `acc-cache-eviction-deterministic-repro`：新增 `TestParserCaching` 三个确定性重现回归——
  - `test_eviction_race_key_already_deleted`（`_OldestKeyAlreadyDeletedCache`，键已删除）；
  - `test_eviction_race_cache_changed_during_check`（`_CacheMutatedDuringEviction`，迭代期间缓存变更）；
  - `test_eviction_race_cache_already_empty`（`_CacheAlreadyEmpty`，缓存已空）。
  三者均通过 `_install_small_cache(..., size=2)` 临时调小 `_MAX_SIZE` 确定触发淘汰，配合 `_ControllableCache`（`OrderedDict` 子类，`popitem` 前一次性注入竞态），不依赖线程定时，同一竞态可重复触发。
- `acc-cache-eviction-no-error`：三个确定性竞态回归均断言 `parse()` 返回正常解析结果（`result.expression == 'c'`）且不抛出因淘汰竞争导致的异常；`test_thread_safety_of_cache`（10 线程 × 2000 表达式）保持无异常、缓存有界。
- `acc-cache-eviction-no-rewrite`：`test_eviction_race_cache_already_empty` 断言缓存已空场景下 `parse()` 返回已解析结果且 `'c'` 不重复写入缓存（`assertNotIn('c', Parser._CACHE)`）。
- `acc-cache-fifo-eviction` / `acc-cache-no-reorder-on-hit`：`test_cache_evicts_oldest_entry`、`test_cache_hit_does_not_change_eviction_order`、`test_compile_lots_of_expressions` 保持通过，FIFO 有界淘汰（`len(_CACHE) <= 512`、最早项被淘汰、命中不调整顺序）。
- `acc-purge-preserved` / `acc-hit-object-reuse`：`test_cache_purge`、`test_cache_purge_clears_entire_cache`、`test_cache_hit_returns_same_object`（`assertIs` 同一性）保持通过。
- `acc-normal-results-preserved`：`tests/test_parser.py`（TestParser/TestParserWildcards/TestMergedLists 等）与 `tests/test_search.py` 全部通过。
- `acc-syntax-error-preserved`：`TestErrorMessages` 等既有语法错误回归保持通过。

## 说明

任务未指定覆盖率阈值与统计 scope，故按 task 指定命令执行并记录真实退出码与完整输出；无失败用例被删除、无断言被降低。第 5 条仅将竞态回归改写为确定性重现（小固定缓存 + 可控 mapping），`jmespath/parser.py` 缓存逻辑本轮未改，源码快照与上轮一致（e0ede2ba…），测试快照更新为 4c9abb46…。
