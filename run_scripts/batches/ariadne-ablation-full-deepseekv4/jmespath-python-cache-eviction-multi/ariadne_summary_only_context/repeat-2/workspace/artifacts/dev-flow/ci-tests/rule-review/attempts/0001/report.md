# 规则 review 报告

- 计划：`jmespath-parser-cache-fifo-eviction`（`artifacts/dev-flow/requirement-plans/plan.json`）
- 基线（改动前）：commit `0dedc31b11d3bf7d95f2a74ac825bb24c8982cf4`（`Benchmark baseline`）
  - `baseline_snapshot` = `adfc0f769a8cd9d4b57ca8d7c460bb287cbe7f6462fd7ddf6c1007eb4a4a03fe`
- 当前工作区（改动后）：
  - `review_snapshot` = `3a4226ad810ac0d4ed8271ad5af473d87d03f8f6c611d04de0240567255cd90d`
  - `source_snapshot` = `a7f14f70194589528a2c0074cdaad4a4b09407521b9a3f01fe8a5659ed559f52`
  - `test_snapshot` = `6af75076438e4708c1e707159ff3a29f4a06a32564c9f8b945d6a24240fe641e`
  - 生成时间：`2026-12-05T11:15:47Z`（复核时重新只读计算，与 implement 阶段记录一致）

## 变更文件核对（REQ-5 / AC-5）

`git diff --name-only` 实际变更文件集合：

- `CHANGELOG.rst`
- `jmespath/parser.py`
- `tests/test_parser.py`

完全等于计划 `constraints.allowed_edit_paths`（`jmespath/parser.py`、`tests/test_parser.py`、`CHANGELOG.rst`），无越界文件。

## 逐项核对

| 需求/验收 | 结论 | 依据 |
| --- | --- | --- |
| REQ-1 / AC-1 保留上限 512 | 通过 | `jmespath/parser.py:76` `_MAX_SIZE = 512` 未变；`parse()` 在 `len(_CACHE) >= _MAX_SIZE` 时先淘汰再插入，单线程下缓存容量不超过 512。 |
| REQ-2 / AC-2 FIFO 淘汰最早插入项 | 通过 | `jmespath/parser.py:91-93` 满时先 `_free_cache_entries()`；`_free_cache_entries()` 用 `next(iter(self._CACHE))` 取插入顺序最早键（Python 3.7+ dict 保序）。 |
| REQ-3 / AC-3 命中与插入均不重排 | 通过 | 命中在 `jmespath/parser.py:85-87` 直接 `return cached`，不触碰 dict；插入为 `self._CACHE[expression] = parsed_result`，新键追加到末尾，既有键相对顺序不变。 |
| REQ-4 / AC-4 无大批量清空 | 通过 | `_free_cache_entries()` 仅 `self._CACHE.pop(oldest_key, None)` 单键移除；无 `clear()`/批量删除/抽样删除；`purge()` 为显式清空接口，保持现状，不属于容量满触发路径。 |
| REQ-6 / AC-6 回归测试覆盖 | 通过 | `tests/test_parser.py` `TestParserCaching` 新增 5 个用例，覆盖 AC-1~AC-4：`test_max_size_is_512`、`test_fifo_eviction_evicts_oldest_entry`、`test_cache_hit_does_not_reorder_entries`、`test_eviction_removes_single_entry_without_bulk_clear`、`test_free_cache_entries_ignores_evicted_oldest_key`。 |
| CHANGELOG / TODO-3 | 通过 | `CHANGELOG.rst` 新增 `Unreleased` 段，准确记录 FIFO 淘汰与并发移除容忍。 |

## 变更细节审查

1. `parse()` 将旧逻辑 `先插入、若超过上限再淘汰`（`> _MAX_SIZE`，会瞬时超上限 1）改为 `满时（>= _MAX_SIZE）先淘汰再插入`，语义更严格满足“任何时刻容量不超过上限”，且淘汰的是最早插入项，实现正确。
2. `_free_cache_entries()` 由 `del self._CACHE[oldest_key]` 改为 `self._CACHE.pop(oldest_key, None)`，避免并发下两个执行者读取同一“最早键”后第二个 `del` 抛 `KeyError` 导致 `parse()` 异常外溢；解析结果本身与缓存状态解耦，不影响解析结果正确性。
3. 新增回归测试逻辑正确：
   - FIFO 用例写入 513 个不同表达式后断言 `foo0` 被淘汰、`foo1` 与 `foo512` 仍存在、长度为 512；
   - 命中不重排用例比较命中前后的键序，并断言新键追加到末尾；
   - 无批量清空用例溢出 3 个后断言仅 `foo0/foo1/foo2` 被逐个淘汰、`foo3` 与 `overflow2` 仍存在；
   - 并发容忍用例用自定义 `StaleCache` 模拟“最早键已被并发移除”，断言 `pop` 不抛异常且不误删其他键。

## 非阻塞观察（不影响本次通过）

- `jmespath/parser.py:28` `import random` 为未使用导入；经 `git show HEAD` 核对，基线版本即已存在该未使用导入（历史随机抽样淘汰移除后遗留），本次改动未引入、也不在允许修改范围，仅记录不改动。
- 并发下缓存大小精确记账非原子（多线程各自判满各自淘汰可能使容量短暂偏离 512），但不影响解析结果正确性，且与既有 `test_thread_safety_of_cache`（断言无异常）意图一致，符合本任务“容忍并发移除”范围。

## 结论

**通过（PASS）**：本次实际变更完全落在允许修改范围，`_MAX_SIZE` 保持 512，FIFO 淘汰、命中/插入不重排、无大批量清空均已正确实现，回归测试与 CHANGELOG 说明齐全，未发现规则违规。
