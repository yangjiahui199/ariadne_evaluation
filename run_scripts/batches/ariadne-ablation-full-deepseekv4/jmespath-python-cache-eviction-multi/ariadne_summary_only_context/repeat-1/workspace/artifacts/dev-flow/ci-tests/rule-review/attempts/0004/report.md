# Rule review — attempt 0004

## 范围与结论

对 `jmespath/parser.py`、`tests/test_parser.py`、`CHANGELOG.rst` 的实际变更（`git diff` 相对 `c6551cd8`）进行本地 review。结论：**通过**。

变更仅涉及缓存逐出逻辑、竞态容忍、注释与回归测试，未触碰解析语法逻辑；新增回归用例可被 `python3 -m unittest tests.test_parser tests.test_search` 实际发现并运行；旧用例未被删除/跳过；既有断言未被放松；未依赖真实外部服务。

## 变更文件与差异

| 文件 | 差异 | 是否在允许范围 |
| --- | --- | --- |
| `jmespath/parser.py` | +38/-8：移除无用 `import random`；`parse()` 满时先逐出再写入、竞态时跳过写回；`_free_cache_entries()` 增加 `StopIteration/KeyError/RuntimeError` 兜底并返回布尔 | 是（仅缓存逐出路径） |
| `tests/test_parser.py` | +88/-0：`TestParserCaching` 新增 `setUp(purge)` 与 6 个回归测试 + 1 个辅助方法 | 是 |
| `CHANGELOG.rst` | +14/-0：记录 FIFO 逐出与竞态容忍语义 | 是 |

`git diff --numstat` 显示 `tests/test_parser.py` 为 88 增 0 删，即未删除或改写任何既有用例/断言。

## 关键实现核验

- **FIFO 逐出顺序**：`parse()` 命中时直接返回（`self._CACHE.get(expression)` 非空即返回，不移动条目）；未命中且 `len(self._CACHE) >= _MAX_SIZE` 时先调用 `_free_cache_entries()` 逐出插入序第一个（最旧）键，再写入新结果。`_free_cache_entries()` 仅 `next(iter(...))` + `del` 一条，不做整表清空。
- **竞态容忍**：`_free_cache_entries()` 内部捕获 `StopIteration`（缓存已空）、`KeyError`（最旧键已被并发删除）、`RuntimeError`（迭代期间字典大小变化）并返回 `False`；`parse()` 外层对同一异常族做防御性捕获，逐出失败时不写回新结果、不传播竞态异常，仍返回已解析的 `ParsedResult`。
- **不变量保持**：`Parser._CACHE = {}`（类级）与 `Parser._MAX_SIZE = 512` 未改；`purge()` 仍为 `cls._CACHE.clear()`。

## 新增回归用例与四项约束核验

### 1. 可被 unittest 命令发现并运行

`python3 -m unittest -v tests.test_parser.TestParserCaching` 实际运行 9 个用例，全部 `ok`，其中包含本次新增：

- 缓存/eviction 顺序：`test_cache_max_size`、`test_cache_evicts_oldest_entries_in_fifo_order`、`test_cache_hit_does_not_reorder_entries`
- 模拟 KeyError：`test_eviction_race_oldest_key_already_deleted`
- 模拟 RuntimeError：`test_eviction_race_cache_resized_during_iteration`
- 模拟 StopIteration：`test_eviction_race_cache_already_empty`

### 2. 未改写测试全局状态

- 新增 `setUp` 调用 `Parser.purge()` 清空类级共享缓存，仅作逐用例确定性隔离，不向其他测试注入残留。
- `_assert_eviction_race_returns_without_caching` 使用 `mock.patch.object(..., side_effect=...)` 的 `with` 上下文管理器，退出自动还原，不留跨用例残留。
- 辅助方法填入的 `stale0..stale511` 键与真实表达式不冲突，后续测试类（`TestParserWildcards`、`TestParsedResultAddsOptions`、`TestRenderGraphvizFile`）的 parse 结果不受影响。

### 3. 未跳过旧用例

- 全量运行 `Ran 53 tests ... OK (skipped=1)`，唯一 skip 为 `tests.test_search.TestPythonSpecificCases.test_can_handle_long_ints`（`skipIf(not hasattr(sys, 'maxint'))`），是 Python 2 `long` 类型的既有 skip，与本次变更无关（`tests/test_search.py` 未修改）。
- 既有缓存用例 `test_cache_purge`、`test_compile_lots_of_expressions`、`test_thread_safety_of_cache` 均 `ok`，未跳过。

### 4. 未放松既有断言

- `git diff --numstat` 确认 `tests/test_parser.py` 为纯新增（88 增 0 删），既有断言逐字保留。
- 既有测试语义未变：`test_compile_lots_of_expressions`、`test_cache_purge`、`test_thread_safety_of_cache` 仍以原断言验证。

### 5. 未依赖真实外部服务

- 新增用例仅使用标准库 `unittest.mock`、`threading`、`random`、`string` 与本地 `jmespath` 解析，无网络、无 socket、无第三方外部服务依赖。

## 结论

缓存 FIFO 逐出与竞态容忍实现正确，回归测试覆盖三类竞态场景，CHANGELOG 与实现一致；`purge()`、缓存命中复用、正常解析结果、语法错误行为均未回归。review 通过。
