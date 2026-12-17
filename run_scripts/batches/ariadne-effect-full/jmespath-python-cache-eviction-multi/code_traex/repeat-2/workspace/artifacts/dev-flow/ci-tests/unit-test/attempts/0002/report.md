# unit_test — 第 3 条：正确处理淘汰时的竞争

- 生成时间：2026-11-27T18:50:19Z
- 结论：passed（exit_code=0）

## 命令

```bash
python3 -m unittest tests.test_parser tests.test_search
```

## 结果

```
.................................................s..
----------------------------------------------------------------------
Ran 52 tests in 0.130s

OK (skipped=1)
```

退出码：0。

## 覆盖的验收点

- `acc-cache-eviction-no-error`：新增 `TestParserCaching.test_eviction_race_key_already_deleted`、`test_eviction_race_cache_changed_during_check`、`test_eviction_race_cache_already_empty` 覆盖淘汰期间键已删除、迭代期间缓存变更、缓存已空三种竞态场景，均断言 `parse()` 返回正常解析结果、不传播异常；既有 `test_thread_safety_of_cache` 并发回归与缓存有界断言保持通过。
- `acc-cache-eviction-no-rewrite`：三种淘汰竞态回归均断言竞态发生后本次解析结果不重复写入缓存（`assertNotIn`）。
- `acc-cache-fifo-eviction` / `acc-cache-no-reorder-on-hit`：`test_cache_evicts_oldest_entry`、`test_cache_hit_does_not_change_eviction_order` 验证超 `_MAX_SIZE` 后缓存有界、最早插入项被淘汰、最新项保留、命中不调整淘汰顺序（FIFO 而非 LRU）。

## 说明

任务未指定覆盖率阈值与统计 scope，故按 task 指定命令执行并记录真实退出码与完整输出；无失败用例被删除、无断言被降低。`tests.test_search` 一并执行通过，确认缓存改动不影响搜索对外行为。
