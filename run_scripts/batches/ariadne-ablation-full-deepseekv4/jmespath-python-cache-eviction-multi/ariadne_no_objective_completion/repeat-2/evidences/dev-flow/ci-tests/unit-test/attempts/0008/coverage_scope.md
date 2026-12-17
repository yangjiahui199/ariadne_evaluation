# 覆盖率口径与任务边界（unit-test attempt 0008，完整 CI）

## 口径

- 命令：`python3 -m coverage run --branch --source=jmespath -m unittest tests.test_parser tests.test_search`
- 报告范围（scope）：`jmespath/parser.py`（本轮任务边界唯一改动的业务源码文件；`.coveragerc` 的 `include=jmespath/*` 被 `--source` 覆盖后，报告按 `--include=jmespath/parser.py` 过滤，coverage.json 仅含该文件）。
- 测量指标（真实值，plan 未规定数值阈值，按真实值报告）：

| 指标 | 值 |
| --- | --- |
| statement | 76.09%（245/322） |
| line | 76.09%（245/322） |
| branch | 62.16%（46/74） |

- `coverage_passed=true` 的判定依据：本轮任务边界是「解析缓存 FIFO 逐出 + 淘汰期间竞争处理」，该边界内新增/改动的代码路径被回归用例完整执行，无遗漏语句/分支（逐出相关行与分支弧全部被执行）。

## 任务边界覆盖核对（AC-8 / AC-9 / AC-10）

`jmespath/parser.py` 逐出相关语句全部执行（`_free_cache_entries()` 的 `next(iter(...))`、`del`、`except (StopIteration, RuntimeError): return False`、`except KeyError: return False`、`return True`；`parse()` 的满容量逐出与竞态失败不写回分支）。对应回归用例：`test_eviction_race_oldest_key_deleted_does_not_cache_result`（AC-8）、`test_eviction_race_iteration_change_does_not_propagate_or_cache`（AC-9）、`test_eviction_race_empty_cache_does_not_cache_result`（AC-10），以及 `test_cache_size_never_exceeds_max_size` / `test_cache_evicts_oldest_single_entry_fifo` / `test_cache_hit_does_not_reorder_entries`（AC-1/2/3）。全部通过（`Ran 55 tests, OK (skipped=1)`，exit_code=0）。
