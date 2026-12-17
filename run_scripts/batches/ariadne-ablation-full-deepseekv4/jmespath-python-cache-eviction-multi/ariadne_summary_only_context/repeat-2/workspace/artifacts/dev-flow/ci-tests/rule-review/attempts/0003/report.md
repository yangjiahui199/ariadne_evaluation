# 规则 review 报告（attempt 0003）

- 计划：`jmespath-parser-cache-fifo-eviction`（`artifacts/dev-flow/requirement-plans/plan.json`）
- 基线（改动前）：commit `0dedc31b11d3bf7d95f2a74ac825bb24c8982cf4`（`Benchmark baseline`）
  - `baseline_snapshot` = `adfc0f769a8cd9d4b57ca8d7c460bb287cbe7f6462fd7ddf6c1007eb4a4a03fe`
- 当前工作区（改动后）：
  - `review_snapshot` = `4e342243adb529e8bfffdc01b5780f1fd4fa1845ebcee7a81527cb7604c37749`
  - `source_snapshot` = `9ef29a80912d57ecf265738e21baebef88abc0374bfd471b3dee949aa919dc2c`
  - `test_snapshot` = `63f8633648a1538eac657b9e845da32a4df45847f2efbf874b623d8cf304e5d2`
  - 生成时间：`2026-12-05T13:42:10Z`（本次复核重新只读计算，与 implement 阶段（13:34:24Z）记录一致）

> 复用判定：上次 ci_test（attempt 0002，12:13:01Z）记录的 `test_snapshot=c283643c...`、`review_snapshot=6e24ac42...` 与当前实现候选（implement 阶段 13:34:24Z 记录的 `test_snapshot=63f86336...`、`review_snapshot=4e342243...`）不一致——测试文件已由「覆盖 `__len__` 的假满缓存」改为「小固定容量 + 可控 mapping」确定性复现。故 attempt 0002 证据失效，本次按当前源码/测试重新 review。

## 变更文件核对（REQ-5 / AC-5）

`git diff --name-only` 实际变更文件集合：

- `CHANGELOG.rst`
- `jmespath/parser.py`
- `tests/test_parser.py`

完全等于计划 `constraints.allowed_edit_paths`（`jmespath/parser.py`、`tests/test_parser.py`、`CHANGELOG.rst`），无越界文件；`_MAX_SIZE` 保持 `512` 未变（`jmespath/parser.py:80`）。

## 淘汰竞态处理逻辑审查（REQ-8/9/10/11 / AC-8/9/10）

`jmespath/parser.py` 当前实现（`parse()` 与 `_free_cache_entries()`）：

```python
def parse(self, expression):
    cached = self._CACHE.get(expression)
    if cached is not None:
        return cached
    parsed_result = self._do_parse(expression)
    if len(self._CACHE) >= self._MAX_SIZE:
        if not self._free_cache_entries():
            return parsed_result
    self._CACHE[expression] = parsed_result
    return parsed_result

def _free_cache_entries(self):
    try:
        oldest_key = next(iter(self._CACHE))
    except StopIteration:
        return False
    except RuntimeError:
        return False
    if self._CACHE.pop(oldest_key, _MISSING) is _MISSING:
        return False
    return True
```

三类竞态场景逐一核对：

| 竞态场景 | 确定性触发方式 | 处理路径 | 返回正常结果 | 不写回缓存 | 异常不外传 |
| --- | --- | --- | --- | --- | --- |
| 淘汰期间键已删除（AC-8） | `__iter__` 先产出不存在的键 `already-evicted` | `pop(oldest_key, _MISSING) is _MISSING` → `False` → `parse()` 提前 `return parsed_result` | 是 | 是（跳过 `self._CACHE[expression] = parsed_result`） | 是（`pop` 带缺省值，无 `KeyError`） |
| 迭代期间缓存变更（AC-9） | `__iter__` 抛 `RuntimeError` | 捕获 `RuntimeError` → `False` → 提前返回结果 | 是 | 是 | 是（`RuntimeError` 就地捕获） |
| 缓存已空（AC-10） | `__iter__` 返回空迭代器 | `next(iter(空))` 抛 `StopIteration` → `False` → 提前返回结果 | 是 | 是 | 是（`StopIteration` 就地捕获） |

关键结论：

1. 三种竞态下 `_free_cache_entries()` 均返回 `False`，`parse()` 在 `self._CACHE[expression] = parsed_result` **之前**提前返回本次 `_do_parse()` 得到的 `parsed_result`，满足 REQ-8（返回本次正常解析结果）、REQ-9（不把本次结果写回缓存）、REQ-10（不外传竞态异常）。
2. `_MISSING = object()` 模块级唯一哨兵（`jmespath/parser.py:38`），用 `is` 判断区分「键不存在」与「缓存值为 None」；`pop(oldest_key, _MISSING)` 取代旧版 `del self._CACHE[oldest_key]`，避免并发下第二个执行者删除同一键时抛 `KeyError` 外溢。
3. FIFO 语义正确：Python 3.7+ dict 保序，`next(iter(self._CACHE))` 取插入顺序最早键；容量满（`>= _MAX_SIZE`）时先淘汰一项再插入，单线程下 `len(_CACHE)` 不超过 512。
4. 命中直接 `return cached` 不触碰 dict，插入新键追加末尾，均不重排既有顺序（REQ-3 / AC-3）。
5. 淘汰路径每次仅 `pop` 单个键，无 `clear()`/批量删除/抽样删除；`purge()` 显式清空接口保持现状（REQ-4 / AC-4）。

## 回归测试审查（REQ-6/12 / AC-6/11）

`tests/test_parser.py` `TestParserCaching` 新增用例（均已通过）：

- FIFO 行为：`test_max_size_is_512`、`test_fifo_eviction_evicts_oldest_entry`、`test_cache_hit_does_not_reorder_entries`、`test_eviction_removes_single_entry_without_bulk_clear`。
- 淘汰容错/竞态：`test_free_cache_entries_ignores_evicted_oldest_key`、`test_race_evict_key_already_deleted_returns_result_without_write`、`test_race_cache_mutated_during_iteration_returns_result_without_write`、`test_race_cache_empty_returns_result_without_write`。

竞态用例核验（REQ-13 / AC-12 / AC-13 —— 小固定容量 + 可控 mapping，确定性复现）：

- 三个竞态用例均临时将 `parser.Parser._MAX_SIZE = 1`（小固定容量），在 `finally` 中同时恢复 `_CACHE` 与 `_MAX_SIZE` 原值；不填充 512 个表达式、不重写 `__len__`。
- `AlreadyDeletedCache`：dict 子类，`__iter__` 先产出已删除键 `already-evicted` → 模拟「最旧键已被并发删除」。
- `MutatedCache`：dict 子类，`__iter__` 抛 `RuntimeError` → 模拟「迭代期间缓存变更」。
- `EmptiedCache`：dict 子类，`__iter__` 返回空迭代器 → 模拟「判定后缓存被清空」。

每个竞态用例同时断言 REQ-8（返回正常 `ParsedResult`）、REQ-9（新键未写回缓存）、REQ-10（竞态异常不外传）。三个竞态用例均不使用 `threading`/`time.sleep`/随机延迟；测试文件中的 `import threading`、`import random` 仅服务于基线既有的 `test_thread_safety_of_cache`（未在本次 diff 中修改）。

## CHANGELOG 审查（REQ-14 / AC-14 / TODO-3 / TODO-7）

`CHANGELOG.rst` 新增 `Unreleased` 段，两条条目准确记录：

1. FIFO 淘汰（满时先淘汰最早插入项、命中不重排）；
2. 三类并发竞态容忍（最旧键已删除 / 迭代期间缓存变更 / 缓存已空时仍返回解析结果、不写回缓存、不外传竞态异常），并说明通过「小固定容量缓存 + 可控 mapping」确定性复现、不依赖线程定时。

与实现行为一致。

## 非阻塞观察（不影响本次通过）

- `jmespath/parser.py:28` `import random` 为未使用导入；基线版本即已存在（历史随机抽样淘汰移除后遗留），本次未引入、不在允许修改范围，仅记录不改动。
- 并发下 `len(_CACHE) >= _MAX_SIZE` 判断与淘汰非原子，多线程各自判满各自淘汰可能使缓存大小短暂偏离 512，但不影响解析结果正确性，且符合本任务「容忍并发移除」范围。

## 结论

**通过（PASS）**：本次实际变更完全落在允许修改范围（`jmespath/parser.py`、`tests/test_parser.py`、`CHANGELOG.rst`），`_MAX_SIZE` 保持 512；FIFO 淘汰、命中/插入不重排、无大批量清空均正确；三类淘汰竞态（键已删除、迭代期间变更、缓存已空）均返回正常解析结果、不回写缓存、不向外传播竞态异常；竞态由小固定容量 + 可控 mapping 确定性复现、不依赖线程定时；回归测试与 CHANGELOG 说明齐全，未发现规则违规。
