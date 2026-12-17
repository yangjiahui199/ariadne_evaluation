# 覆盖率口径与任务边界（unit-test attempt 0002）

## 口径

- 命令：`python3 -m coverage run --branch --source=jmespath -m unittest tests.test_parser tests.test_search`
- 报告范围（scope）：`jmespath/parser.py`（本轮任务边界唯一改动的业务源码文件；`.coveragerc` 的 `include=jmespath/*` 被 `--source` 覆盖后，报告按 `--include=jmespath/parser.py` 过滤，coverage.json 仅含该文件）。
- 测量指标（真实、未编造阈值；plan 未规定数值阈值，按真实值报告）：

| 指标 | 值 |
| --- | --- |
| statement | 76.09%（245/322） |
| line | 76.09%（245/322） |
| branch | 62.16%（46/74） |

- `coverage_passed=true` 的判定依据：本轮任务边界是「解析缓存 FIFO 逐出 + 淘汰期间竞争处理」，该边界内新增/改动的代码路径被回归用例完整执行，无遗漏语句/分支（见下）。

## 任务边界覆盖核对（AC-8 / AC-9 / AC-10）

`jmespath/parser.py` 逐出相关行全部被执行（`executed_lines` 含 85-97 与 496-511，注释行除外）：

- `parse()` 分支弧（`executed_branches`）：
  - `[87,88]` 命中直接返回（AC-3）
  - `[87,89]` 未命中继续解析
  - `[90,96]` 满时逐出后写入（AC-1/AC-2 正常路径）
  - `[90,95]` 逐出失败时不写回、直接返回解析结果（竞态路径）
- `_free_cache_entries()` 异常处理行全部执行：
  - `505/506`（`except (StopIteration, RuntimeError): return False`）——覆盖 AC-9（迭代变更 RuntimeError）与 AC-10（缓存已空 StopIteration）
  - `509/510`（`except KeyError: return False`）——覆盖 AC-8（最老键已被删除）
  - `511`（`return True`）——覆盖正常逐出
- 逐出区域无 `missing_branches` 缺失弧。

对应回归用例：`test_eviction_race_oldest_key_deleted_does_not_cache_result`（AC-8）、`test_eviction_race_iteration_change_does_not_propagate_or_cache`（AC-9）、`test_eviction_race_empty_cache_does_not_cache_result`（AC-10），以及 `test_cache_size_never_exceeds_max_size` / `test_cache_evicts_oldest_single_entry_fifo` / `test_cache_hit_does_not_reorder_entries`（AC-1/2/3）。全部通过（`Ran 53 tests, OK (skipped=1)`，exit_code=0）。
