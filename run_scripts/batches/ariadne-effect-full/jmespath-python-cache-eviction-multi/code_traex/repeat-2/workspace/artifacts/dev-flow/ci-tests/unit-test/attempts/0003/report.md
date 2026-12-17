# unit_test — 第 4 条：保持搜索、清缓存和错误行为

- 生成时间：2026-11-27T19:04:22Z
- 结论：passed（exit_code=0）

## 命令

```bash
python3 -m unittest tests.test_parser tests.test_search
```

## 结果

```
...................................................s..
----------------------------------------------------------------------
Ran 54 tests in 0.140s

OK (skipped=1)
```

退出码：0。

## 覆盖的验收点

- `acc-purge-preserved`：新增 `TestParserCaching.test_cache_purge_clears_entire_cache`，断言 `Parser.purge()` 仍存在并显式清空整个缓存（`len(_CACHE)==0`），purge 后重新解析得到相等结果且后续命中缓存（`is` 恒等）；既有 `test_cache_purge` 回归保持通过。
- `acc-hit-object-reuse`：新增 `TestParserCaching.test_cache_hit_returns_same_object`，用 `assertIs` 断言命中缓存返回同一已解析对象（identity，而非拷贝/重解析）。
- `acc-normal-results-preserved`：`tests/test_parser.py`（TestParser/TestParserWildcards/TestMergedLists 等）与 `tests/test_search.py` 全部通过，覆盖正常表达式解析与搜索对外结果。
- `acc-syntax-error-preserved`：`TestErrorMessages` 等既有语法错误回归保持通过，异常类型与消息不变。
- 既有第 2/3 条回归（`test_cache_evicts_oldest_entry`、`test_cache_hit_does_not_change_eviction_order`、`test_thread_safety_of_cache` 及三种淘汰竞态回归）一并通过，FIFO 有界与淘汰竞态语义未回归。

## 说明

任务未指定覆盖率阈值与统计 scope，故按 task 指定命令执行并记录真实退出码与完整输出；无失败用例被删除、无断言被降低。`tests.test_search` 一并执行通过，确认缓存改动不影响搜索对外行为。
