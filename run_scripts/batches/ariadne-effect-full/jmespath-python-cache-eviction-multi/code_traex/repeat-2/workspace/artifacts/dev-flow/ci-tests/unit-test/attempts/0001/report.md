# unit_test — 第 2 条：缓存按 FIFO 保持容量

- 生成时间：2026-11-27T18:29:55Z
- 结论：passed（exit_code=0）

## 命令

```bash
python3 -m unittest tests.test_parser tests.test_search
```

## 结果

```
..............................................s..
----------------------------------------------------------------------
Ran 49 tests in 0.121s

OK (skipped=1)
```

退出码：0。

## 覆盖的验收点

- `acc-cache-fifo-eviction`：`tests/test_parser.py::TestParserCaching.test_cache_evicts_oldest_entry` 验证超 `_MAX_SIZE` 后缓存有界、最早插入项被淘汰、最新项保留。
- `acc-cache-no-reorder-on-hit`：`TestParserCaching.test_cache_hit_does_not_change_eviction_order` 验证反复命中旧条目不延长其生命周期，淘汰仍按最早插入优先（FIFO 而非 LRU）。
- `acc-cache-eviction-no-error`：既有 `TestParserCaching.test_thread_safety_of_cache`（并发解析无异常）并新增缓存有界断言。

## 说明

任务未指定覆盖率阈值与统计 scope，故按 task 指定命令执行并记录真实退出码与完整输出；无失败用例被删除、无断言被降低。
