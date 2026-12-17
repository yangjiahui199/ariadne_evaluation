# rule_review 报告（attempt 0005）

- 阶段：rule_review（复核累计交付：逐项核对四项产物一致且均在允许范围）
- 本轮任务：复核累计交付（R19 / TODO-9 / AC-19）
- 对照基线：`artifacts/dev-flow/worktree/baseline.json`（baseline_snapshot `adfc0f769a8cd9d4b57ca8d7c460bb287cbe7f6462fd7ddf6c1007eb4a4a03fe`）
- 当前 review_snapshot：`be3eef610c97ef7e2079dbca9b3a034d0ead63e9735edeaf29e18f95a7dc1cc7`（本轮未改动，复用前序）
- 当前 source_snapshot：`8c9f036ff16a7198a32f08f3983fa0dffa287a5b7daaf66e9642c2c07433b184`（本轮未改动，复用前序）
- 当前 test_snapshot：`93cca3afd71f5e00299c1568e054fd8176d6e6a51c0d73bc6ca651a96caa0d77`（本轮未改动，复用前序）
- 结论：passed

## 0. 复核范围与方法

本轮为累计交付的本地验收复核（REQ-1~REQ-7 / R1–R19），逐项核对以下四项产物是否相互一致且均限于允许文件范围、无越界改动：

1. **缓存逻辑**（`jmespath/parser.py`）：有界缓存、默认上限 512、FIFO 淘汰、命中复用同一 `ParsedResult` 且不重排/不提升优先级。
2. **淘汰竞态边界**（`jmespath/parser.py`）：键已删除（KeyError）/迭代中变更（RuntimeError）/缓存已空（StopIteration）时直接返回已解析结果、不写回缓存、不把缓存撑大、不传播异常。
3. **回归测试**（`tests/test_parser.py`）：覆盖缓存顺序与 KeyError/RuntimeError 竞态，且不改写测试全局状态、不跳过旧用例、不放宽断言、不用真实外部服务。
4. **用户可见说明**（`CHANGELOG.rst` 与 `Parser.parse` docstring/注释）：含新行为、边界与兼容例子，并明确写明两句必需语义。

无缺陷即本轮不引入任何新改动；仅执行本地 review 与指定单测。

## 1. 变更文件范围（R6 / AC-6）

`git diff --name-only`（相对 `HEAD` 的累计未提交变更）仅列出 3 个文件，全部落在允许集合内：

- `jmespath/parser.py`
- `tests/test_parser.py`
- `CHANGELOG.rst`

未改动任何禁止文件：`setup.py`、`setup.cfg`、`requirements.txt`、`tox.ini`，以及 `jmespath` 下的 `lexer.py`、`ast.py`、`visitor.py`、`exceptions.py`、`functions.py`、`compat.py`、`__init__.py` 均无 diff。依赖声明无变化，依赖与不相关行为不变（R7）。本轮复核未引入任何新源码/测试改动，diff 与上轮一致。

## 2. 缓存逻辑逐项核验（R1–R4 / AC-1–AC-4）

| 需求 | 要求 | 实际实现 | 结论 |
| --- | --- | --- | --- |
| R1 | 保留有界缓存与默认上限 512 | `Parser._CACHE = {}`、`Parser._MAX_SIZE = 512` 保留不变 | 通过 |
| R2 | 容量满时 FIFO 淘汰：先移除最旧一项再写入 | `parse()` 在 `len(_CACHE) >= _MAX_SIZE` 时先 `_free_cache_entries()`，其 `next(iter(_CACHE))` 取最旧 key 后 `del`，再 `_CACHE[expression] = parsed_result` | 通过 |
| R3 | 不得大量/整批清空缓存 | `_free_cache_entries` 单条 `del`，无 `clear()`/批量删除 | 通过 |
| R4 | 缓存命中不调整插入顺序 | `cached = _CACHE.get(expression); if cached is not None: return cached`，`dict.get` 不改插入顺序，直接返回同一 `ParsedResult` | 通过 |

容量上界核验：满时先淘汰一条再插入，插入后 `len(_CACHE) <= _MAX_SIZE`；不满时插入后仍 `<= _MAX_SIZE`，缓存不再超过 `_MAX_SIZE`。

## 3. 淘汰竞态边界逐项核验（R5 / R10 / AC-5 / AC-10）

`_free_cache_entries()` 以 `try: oldest_key = next(iter(_CACHE)); del _CACHE[oldest_key] except (KeyError, StopIteration, RuntimeError): return False` 实现，`parse()` 在返回 `False` 时直接 `return parsed_result`（跳过写回）：

| 竞态场景 | 触发方式 | 处理结果 | 结论 |
| --- | --- | --- | --- |
| 键已删除（KeyError） | 最旧 key 已被并发移除，`del` 抛 KeyError | 返回 False → `parse()` 直接返回已解析结果、不写回缓存、不传播异常 | 通过 |
| 迭代中变更（RuntimeError） | 迭代器创建后缓存大小改变，`next` 抛 RuntimeError | 返回 False → 同上 | 通过 |
| 缓存已空（StopIteration） | 并发 purge 清空缓存，`next` 抛 StopIteration | 返回 False → 同上 | 通过 |

三种场景均：返回与冷解析一致的结果、不把本次结果写回缓存（不撑大缓存）、不把竞态异常传播给调用方。

## 4. 回归测试逐项核验（R15–R17 / AC-15–AC-17）

- **缓存顺序**：`test_cache_evicts_oldest_entry_when_full`（小容量 2 下 A、B、C，断言缓存 `['b','c']`）、`test_cache_hit_does_not_reorder_entries`（`assertIs(hit, first)` 且顺序 `['a','b']` 不变）——覆盖 FIFO 淘汰顺序与命中不重排。
- **竞态模拟**：`_OldestEntryAlreadyRemoved`（KeyError）、`_CacheChangedDuringIteration`（RuntimeError）、`_PurgedDuringEviction`（StopIteration）三类模拟，对应 `test_eviction_race_*` 断言：结果与冷解析一致（`parsed` 与 `search()`）、`assertNotIn(expression, _CACHE)` 不写回、无异常传播。
- **测试卫生**：所有新增测试通过 `try/finally` 或 `setUp/tearDown` 快照并恢复 `Parser._CACHE`/`Parser._MAX_SIZE`，不改写测试全局状态；未新增 `skip`/`skipTest`/`xfail`；未放宽既有断言；未使用真实外部服务（仅本地 unittest 与内存字典模拟）。

## 5. 用户可见说明逐项核验（R18 / AC-18）

- `CHANGELOG.rst` 新增 `Next Release (unreleased)` 条目，`Parser.parse` docstring 及 `_free_cache_entries` 注释补充新行为、边界与兼容例子。
- **两句必需语义均已写明**：
  - 「FIFO 缓存命中不提升（不重排）优先级」：docstring “a FIFO cache hit does not promote (does not reorder) priority”；CHANGELOG “A FIFO cache hit does not promote (does not reorder) the entry's priority”。
  - 「淘汰失败（竞态）时直接返回已解析结果且不把缓存撑大」：docstring “the already-parsed result is returned directly and is not written back to the cache, so the cache is not grown”；CHANGELOG “return the already-parsed result directly and do not write it back to the cache, so the cache is not grown”。
- **兼容例子**：docstring 写明命中复用同一对象、`search()` 语义不变、`Parser.purge()` 仍清空缓存、非法表达式仍抛原异常且不缓存。
- 说明为纯文档/注释，不含可执行语句，未新增功能、未改变既有解析/缓存行为。

## 6. 四项产物一致性结论

缓存逻辑（有界/512/FIFO/命中复用不重排）、竞态边界（三场景直接返回已解析结果、不写回、不撑大、不传播异常）、回归测试（顺序 + KeyError/RuntimeError/StopIteration 竞态 + 测试卫生四约束）、用户可见说明（新行为/边界/兼容例子 + 两句必需语义）四项相互一致，且均限于允许文件范围、无越界改动。未发现缺陷，本轮未引入任何新改动（R19 / AC-19）。rule_review 通过。
