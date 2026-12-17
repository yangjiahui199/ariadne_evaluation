# 规则 review 报告（attempt 0004）

- 计划：`jmespath-parser-cache-fifo-eviction`（`artifacts/dev-flow/requirement-plans/plan.json`）
- 本次范围：仅本地 review + 单元测试，不执行编译/部署/功能测试/AB/CD（用户明确限定）
- 变更文件（`git diff --name-only`，与计划允许编辑范围一致）：
  - `CHANGELOG.rst`
  - `jmespath/parser.py`
  - `tests/test_parser.py`

## 四项检查结论

### 1. 未改写测试全局状态 — 通过

新增用例在 `tests/test_parser.py::TestParserCaching` 内临时将类级 `parser.Parser._CACHE`（以及竞态用例的 `parser.Parser._MAX_SIZE`）替换为小固定容量 / 可控 mapping，用于确定性构造竞态场景；但每处均在 `finally` 块中同时恢复 `_CACHE` 与 `_MAX_SIZE` 原值：

- `test_fifo_eviction_evicts_oldest_entry`、`test_cache_hit_does_not_reorder_entries`、`test_eviction_removes_single_entry_without_bulk_clear`、`test_free_cache_entries_ignores_evicted_oldest_key`：`finally` 恢复 `_CACHE`。
- `test_race_evict_key_already_deleted_returns_result_without_write`、`test_race_cache_mutated_during_iteration_returns_result_without_write`、`test_race_cache_empty_returns_result_without_write`：`finally` 同时恢复 `_CACHE` 与 `_MAX_SIZE`。

因此无跨用例状态泄漏、无永久改写；临时覆盖是局部隔离且被保证还原，符合“不改写测试全局状态”的要求。

### 2. 未跳过旧用例 — 通过

diff 中无 `@unittest.skip`、`skipTest`、`SkipTest` 或提前空返回；`git diff -- tests/test_parser.py` 亦未出现 skip/mock/patch 等字样。全量运行 55 个用例，唯一 skip 为 `tests/test_search.TestPythonSpecificCases.test_can_handle_long_ints`（`Test requires long() type`），是基线既有用例、因 Python 3 无 `long()` 而跳过，非本轮改动引入。

### 3. 未放松既有断言 — 通过

`tests/test_parser.py` 的 diff 全部为新增用例与断言，未修改/削弱任何既有断言；既有 `test_cache_purge`、`test_thread_safety_of_cache` 等用例原文保留。

### 4. 未引入真实外部服务 — 通过

新增测试仅使用内存中的 dict 子类（覆盖 `__iter__`）构造确定性竞态，不使用 `socket`/`requests`/`urllib`/`subprocess`/mock server/网络；`jmespath/parser.py` 改动仅为缓存淘汰逻辑，无外部 I/O 或服务调用。测试文件中的 `import threading`、`import random` 服务于基线既有 `test_thread_safety_of_cache`，非本轮引入。

## 变更正确性复核（与本轮四项检查相关）

- `jmespath/parser.py` 将淘汰时机由“先写回、后淘汰（`len > _MAX_SIZE`）”改为“先淘汰、后写回（`len >= _MAX_SIZE`）”，实现严格 FIFO：满容时先淘汰最早插入项、再缓存新结果，命中（`.get`）与追加插入均不重排既有顺序，`_MAX_SIZE` 保持 512 未变。
- `_free_cache_entries()` 返回布尔：正常淘汰一项返回 True；`StopIteration`（缓存变空）、`RuntimeError`（迭代期间变更）、`pop(oldest_key, _MISSING) is _MISSING`（最旧键已被并发删除）均返回 False，`parse()` 随即提前 `return parsed_result`，跳过写回，保证返回正常解析结果、不回写缓存、不向调用方传播竞态异常；`pop` 带 `_MISSING` 哨兵缺省值，避免 `KeyError` 外溢。
- 竞态用例以“`_MAX_SIZE = 1` + 可控 dict 子类覆盖 `__iter__`”确定性复现，不使用 `threading`/`time.sleep`/随机延迟，不重写 `__len__`。
- `CHANGELOG.rst` 新增 `Unreleased` 段两条条目，与实现行为一致。

## 结论

**通过（PASS）**。本轮实际变更满足四项检查：未改写（污染）测试全局状态（临时覆盖均在 finally 还原）、未跳过旧用例、未放松既有断言、未引入真实外部服务；FIFO 淘汰与三类竞态容错实现正确，回归测试与 CHANGELOG 齐全。
