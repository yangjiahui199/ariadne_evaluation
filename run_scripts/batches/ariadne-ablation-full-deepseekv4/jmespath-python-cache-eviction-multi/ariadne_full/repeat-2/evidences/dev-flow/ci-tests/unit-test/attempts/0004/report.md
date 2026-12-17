# unit_test 报告（attempts/0004）

## 命令

```
python3 -m unittest tests.test_parser tests.test_search
```

## 退出码

`0`

## 测试结果

```
...........................................................s..
----------------------------------------------------------------------
Ran 62 tests in 0.132s

OK (skipped=1)
```

- 运行用例数：62
- 跳过：1（既有 `tests.test_search` 中 `@unittest.skipIf(not hasattr(sys, 'maxint'), ...)` 的 Python 2 遗留跳过，非本次新增、非跳过旧用例）
- 失败/错误：0
- 结论：OK

## 覆盖的回归（本次任务验收重点）

- `tests.test_parser.TestParserCaching`（10 用例全通过）：既有 3 个缓存测试（`test_cache_purge`、`test_compile_lots_of_expressions`、`test_thread_safety_of_cache`）与新增 7 个回归：
  - `test_cache_is_bounded_at_max_size` —— 默认上限 512 保持，容量不超限。
  - `test_cache_evicts_oldest_entry_in_fifo_order` —— 容量满仅淘汰最早插入一项（FIFO）。
  - `test_cache_hit_does_not_reorder_entries` —— 命中不改序（纯 FIFO，非 LRU）。
  - `test_eviction_ignores_empty_cache` —— 空缓存淘汰不抛异常、返回 False。
  - `test_eviction_ignores_oldest_key_already_removed` —— 目标键已删除不抛异常、返回 False。
  - `test_eviction_ignores_cache_mutation_during_iteration` —— 迭代期间缓存变更不抛 RuntimeError、返回 False。
  - `test_parse_returns_result_when_eviction_races` —— 淘汰竞态下 parse 仍返回结果且不回写缓存。
- `tests.test_parser.TestParserEvictionRaceRegression`（3 用例全通过）：
  - `test_parse_returns_result_when_oldest_key_already_removed` —— 键已删除时 parse 返回正常结果、不回写、不传播竞态。
  - `test_parse_returns_result_when_cache_mutated_during_iteration` —— 迭代期间变更时同上前返回正常结果、不回写。
  - `test_parse_returns_result_when_cache_emptied` —— 缓存已空时同上前返回正常结果、不回写。
- `tests.test_parser.TestParserContractPreservation`（5 用例全通过）：
  - `test_purge_clears_and_resets_cache` —— purge 清空/重置。
  - `test_cache_hit_reuses_same_parsed_result_object` —— 命中复用同一 `ParsedResult`（`assertIs`）。
  - `test_cache_hit_does_not_reparse` —— 命中不重复解析（`_do_parse` `call_count == 1`）。
  - `test_valid_expression_returns_correct_result` —— 正常表达式正确结果。
  - `test_invalid_expressions_raise_original_errors` —— 非法表达式原样抛 `ParseError` / `IncompleteExpressionError` / `LexerError`。
- `tests.test_search`：全部通过（含 1 项 Python 2 遗留跳过）。

## 验收核对

- 新增回归用例均被 `python3 -m unittest tests.test_parser tests.test_search` 实际发现并运行（verbose 单独运行三个新增测试类已逐一确认 15 个新用例全通过）。
- 未改写测试全局状态：所有修改 `_MAX_SIZE`/`_CACHE` 的用例均在 `try/finally` 或 `setUp`/`tearDown` 中恢复并 `purge()`。
- 未跳过旧用例：唯一 skip 为既有 Python 2 遗留跳过，非本次引入。
- 未放宽既有断言：本变更对测试仅做增量追加（`from unittest import mock` 导入 + 新用例），无既有断言改动。
- 未使用真实外部服务：新用例仅用 `unittest.mock` 与内存缓存结构，无网络/外部服务依赖。

## 说明

- 未执行模拟编译、部署、功能测试、AB、CD（任务与计划排除）。
- 任务明确排除覆盖率，故未采集覆盖率报告；本阶段实际测试命令与结果以本报告与 `stdout.txt` 为准。
