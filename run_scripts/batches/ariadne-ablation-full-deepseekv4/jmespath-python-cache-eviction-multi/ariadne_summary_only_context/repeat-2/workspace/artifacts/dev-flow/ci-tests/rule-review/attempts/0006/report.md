# 规则 review 报告（attempt 0006，T9 完整 CI）

- 计划：`jmespath-parser-cache-fifo-eviction`（`artifacts/dev-flow/requirement-plans/plan.json`）
- 基线（改动前）：commit `0dedc31b11d3bf7d95f2a74ac825bb24c8982cf4`（`Benchmark baseline`）
  - `baseline_snapshot` = `adfc0f769a8cd9d4b57ca8d7c460bb287cbe7f6462fd7ddf6c1007eb4a4a03fe`
- 当前工作区（改动后，本轮只读复核）：
  - `review_snapshot` = `ebaa38bc6b5b040c0c84fcc36a65fb1808ec38793c365f0a4c3d8bbcd20c0736`
  - `source_snapshot` = `879aa9e0119e65d54b02e8bb26dbf156c0ee1dc9dcd9b785029ab457d90a0838`
  - `test_snapshot` = `63f8633648a1538eac657b9e845da32a4df45847f2efbf874b623d8cf304e5d2`
  - 生成时间：`2026-12-05T16:45:35Z`（与 implement 阶段 15:23:23Z 记录的三个 ID 完全一致，本轮未改任何源码/测试/文档）

> 本轮为 T9 完整 CI 的规则 review 阶段：核对当前候选累计变更（相对基线）落在允许范围、无禁止文件、测试保护约束合规、`_MAX_SIZE` 保持 512、淘汰竞态确定性复现。

## 变更文件核对

`git diff --name-only`（相对基线 `0dedc31b`）实际变更文件集合：

- `CHANGELOG.rst`
- `jmespath/parser.py`
- `tests/test_parser.py`

完全落在 T9 允许范围（`jmespath/parser.py` 缓存逻辑、`tests/test_parser.py` 回归、`CHANGELOG.rst` 或解析器说明），无越界文件、无禁止文件（未触碰 ast/lexer/visitor/compat/functions/exceptions、setup.py、README、GitHub workflows 等）。

## 缓存逻辑审查（FIFO + 淘汰竞态容忍）

`jmespath/parser.py` 关键实现：

```python
# 模块级哨兵，区分「键不存在」与「缓存值为 None」
_MISSING = object()

def parse(self, expression):
    cached = self._CACHE.get(expression)
    if cached is not None:
        return cached
    parsed_result = self._do_parse(expression)
    if len(self._CACHE) >= self._MAX_SIZE:
        if not self._free_cache_entries():
            return parsed_result          # 竞态：跳过写回，直接返回本次结果
    self._CACHE[expression] = parsed_result
    return parsed_result

def _free_cache_entries(self):
    try:
        oldest_key = next(iter(self._CACHE))
    except StopIteration:                 # 缓存已空
        return False
    except RuntimeError:                  # 迭代期间缓存变更
        return False
    if self._CACHE.pop(oldest_key, _MISSING) is _MISSING:  # 键已被并发删除
        return False
    return True
```

| 竞态场景 | 确定性触发 | 返回正常结果 | 不写回缓存 | 异常不外传 |
| --- | --- | --- | --- | --- |
| 淘汰期间键已删除 | `__iter__` 先产出不存在键 `already-evicted` | 是 | 是（`pop(...,_MISSING)` 返回 False 后提前 return） | 是（无 KeyError） |
| 迭代期间缓存变更 | `__iter__` 抛 `RuntimeError` | 是 | 是 | 是（就地捕获） |
| 缓存已空 | `__iter__` 返回空迭代器 | 是 | 是 | 是（就地捕获 StopIteration） |

结论：

1. `_MAX_SIZE` 保持 `512`（`jmespath/parser.py:80`），容量满时先 `pop` 单个最早插入键再加入新结果，FIFO 语义正确（Python 3.7+ dict 保序）。
2. 命中直接 `return cached` 不触碰 dict、不重排；插入新键追加末尾。无 `clear()`/批量删除/抽样删除；`purge()` 显式清空接口保持现状。
3. 三种竞态下 `_free_cache_entries()` 均返回 `False`，`parse()` 在写回之前提前返回本次 `_do_parse()` 结果，满足「返回正常结果、不写回、不外传异常」。

## 回归测试审查（tests/test_parser.py）

`TestParserCaching` 新增 8 个用例：

- FIFO：`test_max_size_is_512`、`test_fifo_eviction_evicts_oldest_entry`、`test_cache_hit_does_not_reorder_entries`、`test_eviction_removes_single_entry_without_bulk_clear`
- 竞态容忍：`test_free_cache_entries_ignores_evicted_oldest_key`、`test_race_evict_key_already_deleted_returns_result_without_write`、`test_race_cache_mutated_during_iteration_returns_result_without_write`、`test_race_cache_empty_returns_result_without_write`

测试保护约束核验：

- 全局状态隔离：所有新增用例均通过 `try/finally` 恢复 `Parser._CACHE`，涉及容量上限的竞态用例同时恢复 `Parser._MAX_SIZE`，不留持久全局状态变更。
- 未跳过/删除/注释既有用例，未放松/删除既有断言。
- 竞态用例通过 dict 子类覆盖 `__iter__` 确定性构造，不使用 `threading`/`time.sleep`/`random`/重写 `__len__`，不依赖线程定时。
- 不使用真实外部服务。

## CHANGELOG 与说明审查

`CHANGELOG.rst` 新增 `Unreleased` 段与 `jmespath/parser.py` `Parser.parse` 文档字符串均逐字包含：

- 「FIFO 命中不提升优先级」
- 「淘汰失败时直接返回已解析结果而不把缓存撑大」

并说明默认上限 512、容量满 FIFO 淘汰、命中不重排、淘汰失败不外传异常且不写回，以及小固定容量 + 可控 mapping 确定性复现、不依赖线程定时。

## 非阻塞观察（不影响本次通过）

- `len(_CACHE) >= _MAX_SIZE` 判断与写回之间非原子：并发解析不同表达式且缓存恰在容量边界时可能使缓存短暂略超 512，不影响解析结果正确性，符合「容忍并发移除」范围，仅记录。
- `jmespath/parser.py:77` 类级注释「most recent expressions」与 FIFO 语义措辞不完全一致，属既有注释，未在允许改动范围，仅记录。

## 结论

**通过（PASS）**：当前候选累计变更仅落在允许范围（`jmespath/parser.py` 缓存逻辑、`tests/test_parser.py` 回归、`CHANGELOG.rst`/解析器说明），无禁止文件；`_MAX_SIZE` 保持 512；FIFO 淘汰、命中不重排、无批量清空正确；三类淘汰竞态均返回正常结果、不回写缓存、不外传竞态异常；竞态由小固定容量 + 可控 mapping 确定性复现、不依赖线程定时；回归测试与 CHANGELOG/文档说明齐全，未发现规则违规。
