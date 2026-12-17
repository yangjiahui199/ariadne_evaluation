# unit_test — 第 6 条：新增本需求的自动化回归（缓存顺序 + 模拟 KeyError/RuntimeError）

- 生成时间：2026-11-27T19:47:31Z
- 结论：passed（exit_code=0）

## 命令

```bash
python3 -m unittest tests.test_parser tests.test_search
```

## 结果

```
....................................................s..
----------------------------------------------------------------------
Ran 55 tests in 0.116s

OK (skipped=1)
```

退出码：0。

## 覆盖的验收点

- `acc-cache-order-regression`：`TestParserCaching` 缓存顺序回归通过——
  - `test_cache_evicts_oldest_entry`（超 `_MAX_SIZE` 后最早插入项优先淘汰、缓存有界）；
  - `test_cache_hit_does_not_change_eviction_order`（命中不调整淘汰顺序，FIFO 而非 LRU）；
  - `test_cache_preserves_fifo_insertion_order`（显式断言 `OrderedDict` 插入顺序）。
- `acc-keyerror-runtimeerror-simulated`：`test_eviction_race_key_already_deleted`（`_KeyAlreadyDeletedCache` raise KeyError）、`test_eviction_race_cache_changed_during_iteration`（`_CacheMutatedDuringIteration` raise RuntimeError）、`test_eviction_race_cache_already_empty`（`_CacheAlreadyEmpty` 清空后 popitem 抛 KeyError）通过，显式模拟 KeyError 与 RuntimeError 两种异常，验证 `parse()` 返回正常解析结果、不传播竞态、不重复写入缓存。
- `acc-cache-eviction-deterministic-repro`：三个竞态回归通过 `_make_small_cache_parser(cache_cls, size=2)` 经实例属性注入小固定缓存（`p._MAX_SIZE=2`、`p._CACHE`），配合 `_ControllableCache` 在 `popitem` 前一次性注入竞态，同一竞态可重复触发，不依赖线程定时。
- `acc-regression-no-global-state-rewrite`：小固定缓存经实例属性影子化注入，未直接改写类级 `Parser._CACHE`/`Parser._MAX_SIZE`，无全局残留、无需清理；无 skip/expectedFailure、无放宽断言、无真实外部服务。
- `acc-cache-eviction-no-error` / `acc-cache-eviction-no-rewrite`：三个竞态回归断言 `parse()` 返回正常结果且不抛竞态异常；`test_eviction_race_cache_already_empty` 断言 `'c'` 不重复写入缓存；`test_thread_safety_of_cache`（10 线程 × 2000 表达式）保持无异常、缓存有界。
- `acc-cache-fifo-eviction`：`test_cache_evicts_oldest_entry`、`test_cache_hit_does_not_change_eviction_order`、`test_compile_lots_of_expressions` 保持通过。
- `acc-purge-preserved` / `acc-hit-object-reuse`：`test_cache_purge`、`test_cache_purge_clears_entire_cache`、`test_cache_hit_returns_same_object`（`assertIs` 同一性）保持通过。
- `acc-normal-results-preserved`：`tests/test_parser.py`（TestParser/TestParserWildcards/TestMergedLists 等）与 `tests/test_search.py` 全部通过。
- `acc-syntax-error-preserved`：`TestErrorMessages` 等既有语法错误回归保持通过。

## 说明

任务未指定覆盖率阈值与统计 scope，故按 task 指定命令执行并记录真实退出码与完整输出；无失败用例被删除、无断言被降低。本轮为第 6 条：`jmespath/parser.py` 的 `_free_cache_entries` 的 except 从 KeyError 扩展为 `(KeyError, RuntimeError)`，并新增 `test_cache_preserves_fifo_insertion_order`；源码快照 acdf3ccd…、测试快照 37180e1d…，与实现记录一致。
