# rule_review 报告（attempt 0001）

## 结论

**PASS**：已落地变更符合需求 R1–R4 与允许变更范围，未越界、未改动禁止文件。

## 变更范围核对（git diff HEAD c6551cd8）

| 文件 | 变更内容 | 是否在允许范围 |
| --- | --- | --- |
| `jmespath/parser.py` | 仅缓存相关注释补充 + 移除不再使用的 `import random`；无解析语法/业务逻辑改动 | 是（允许路径，仅缓存相关） |
| `tests/test_parser.py` | 仅 `TestParserCaching` 新增 `setUp(purge)` 与 3 个回归测试；未删改既有用例 | 是 |
| `CHANGELOG.rst` | 顶部新增 `Unreleased` 节，记录缓存逐出策略 | 是 |

未触碰计划 `constraints.forbidden_paths` 中任何禁止文件。

## 需求逐项核对

- **R1 保留有界解析缓存与默认上限 512 —— PASS**
  - `Parser._CACHE = {}`（类级）保持不变，`Parser._MAX_SIZE = 512` 保持不变（`jmespath/parser.py:77-78`）。
  - 写入路径 `parse()` 在插入后仅当 `len(self._CACHE) > self._MAX_SIZE` 时触发逐出（`jmespath/parser.py:96-98`），容量不超过 512。

- **R2 缓存满时按 FIFO 逐出最早插入项，仅一项，不做大规模清空 —— PASS**
  - `_free_cache_entries()` 用 `oldest_key = next(iter(self._CACHE)); del self._CACHE[oldest_key]`，每次溢出仅删除字典插入顺序中的第一个（最早）键（`jmespath/parser.py:498-503`）。
  - 无批量清空逻辑；`purge()` 是独立的显式清空 API，语义保留。
  - 说明：实现为“先插入新结果、超限后逐出一个最旧条目”，与需求描述的“逐出最早一项后再加入新结果”在可观察终态上等价（缓存保持 512、最旧条目被逐出、最新条目在场）。

- **R3 缓存命中不调整条目顺序 —— PASS**
  - `parse()` 命中路径 `cached = self._CACHE.get(expression); if cached is not None: return cached` 直接返回，不重新插入、不移动键（`jmespath/parser.py:86-91`）。

- **R4 缓存既有语义与兼容性保持 —— PASS**
  - `purge()` 清空语义、类级缓存跨实例共享、解析结果一致性均未改变。
  - 移除的 `import random` 为无用导入，无功能影响。

## 回归测试核对（tests/test_parser.py）

- `test_cache_max_size`：断言 `_MAX_SIZE == 512` 且解析 512 项后 `len(_CACHE) <= 512`，覆盖 A1。
- `test_cache_evicts_oldest_entries_in_fifo_order`：解析 513 项后长度 512、`foo0` 被逐出、`foo1` 保留、最新项在场；再加一项仅逐出一个条目，覆盖 A2。
- `test_cache_hit_does_not_reorder_entries`：命中 `bar10/bar5/bar0` 前后插入顺序一致，覆盖 A3。
- 既有 `test_cache_purge`、`test_compile_lots_of_expressions`、`test_thread_safety_of_cache` 保留未改动。
- 测试 `setUp` 调用 `Parser.purge()`，保证类级共享缓存的逐出顺序断言确定性。

## 变更性质说明

基线 HEAD（`c6551cd8`）中 `parse/_free_cache_entries` 已具备上述 FIFO 单条逐出语义；本次落地变更为“行为保持不变 + 明确注释 + 移除无用 `import random` + 补齐回归测试 + CHANGELOG 记录”，符合计划 `T-IMP-1/2/3` 的“若已满足则保持行为不变并明确说明”的要求。
