# unit_test 报告（attempts/0003）

## 命令

```
python3 -m unittest tests.test_parser tests.test_search
```

## 退出码

`0`

## 测试结果

```
........................................................s..
----------------------------------------------------------------------
Ran 59 tests in 0.130s

OK (skipped=1)
```

- 运行用例数：59
- 跳过：1
- 失败/错误：0
- 结论：OK

## 覆盖的契约回归（本次任务验收重点）

- `tests.test_parser.TestParserContractPreservation`（5 用例全通过）：
  - `test_purge_clears_and_resets_cache` —— purge 清空/重置。
  - `test_cache_hit_reuses_same_parsed_result_object` —— 命中复用同一 `ParsedResult`（`assertIs`）。
  - `test_cache_hit_does_not_reparse` —— 命中不重复解析（`_do_parse` `call_count == 1`）。
  - `test_valid_expression_returns_correct_result` —— 正常表达式正确结果。
  - `test_invalid_expressions_raise_original_errors` —— 非法表达式原样抛 `ParseError` / `IncompleteExpressionError` / `LexerError`。
- `tests.test_parser.TestParserCaching`（10 用例全通过）：含既有 3 个缓存测试（`test_cache_purge`、`test_compile_lots_of_expressions`、`test_thread_safety_of_cache`）与新增 7 个回归（容量 512 保持、FIFO 单条目淘汰、命中不改序、空缓存、目标键已删除、迭代期间变更、竞态下 parse 仍返回结果且不写回）。
- `tests.test_search`：全部通过。

## 说明

- 覆盖 `tests.test_parser`（含缓存 FIFO 淘汰、淘汰竞态与保留契约回归）与 `tests.test_search`。
- 未执行模拟编译、部署、功能测试、AB、CD（按任务与计划 `excluded_steps` / REQ-6）。
- 任务明确排除覆盖率，故未采集覆盖率报告；本阶段实际测试命令与结果以本报告与 `stdout.txt` 为准。
