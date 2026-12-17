# rule_review 报告（attempt 0004）

- 阶段：rule_review（本地差异与规则检查）
- 本轮任务：仅更新用户可见的 `Parser.parse` 缓存说明（R18 / TODO-8 / AC-18）
- 对照基线：`artifacts/dev-flow/worktree/baseline.json`（baseline_snapshot `adfc0f769a8cd9d4b57ca8d7c460bb287cbe7f6462fd7ddf6c1007eb4a4a03fe`）
- 当前 review_snapshot：`be3eef610c97ef7e2079dbca9b3a034d0ead63e9735edeaf29e18f95a7dc1cc7`
- 当前 source_snapshot：`8c9f036ff16a7198a32f08f3983fa0dffa287a5b7daaf66e9642c2c07433b184`
- 当前 test_snapshot：`93cca3afd71f5e00299c1568e054fd8176d6e6a51c0d73bc6ca651a96caa0d77`
- 结论：passed

## 1. 变更文件范围（R6 / AC-6）

`git diff --name-only`（相对 `HEAD` 的累计未提交变更）仅列出 3 个文件，全部落在允许集合内：

- `jmespath/parser.py`
- `tests/test_parser.py`
- `CHANGELOG.rst`

未改动任何禁止文件：`setup.py`、`setup.cfg`、`requirements.txt`、`tox.ini`，以及 `jmespath` 下的 `lexer.py`、`ast.py`、`visitor.py`、`exceptions.py`、`functions.py`、`compat.py`、`__init__.py` 均无 diff。依赖声明无变化，依赖与不相关行为不变。

## 2. 本轮说明性改动核验（R18 / AC-18）

本轮（seq 7）的说明性改动仅限两处，均为纯说明、不含可执行逻辑：

1. **`CHANGELOG.rst`**：新增 `Next Release (unreleased)` 条目，描述有界解析缓存改为 FIFO 淘汰、命中不提升优先级、以及淘汰竞态时直接返回已解析结果且不写回缓存。纯文本说明，无任何代码。
2. **`jmespath/parser.py` 的 `Parser.parse` docstring 与注释**：新增 docstring 描述 `parse()` 的有界 FIFO 缓存行为、边界与兼容例子；新增 `_free_cache_entries` 返回 `False` 分支的内联注释；`_free_cache_entries` 也补充了 docstring 说明其 True/False 语义与三种竞态映射。以上均为注释/docstring，不改变任何可执行语句。

### 2.1 要求的两句语义均已写明

- **FIFO 缓存命中不提升（不重排）优先级**：docstring 写明 “A cache hit … does not change the entry's insertion order: a FIFO cache hit does not promote (does not reorder) priority”；CHANGELOG 写明 “A FIFO cache hit does not promote (does not reorder) the entry's priority”。
- **淘汰失败（竞态）时直接返回已解析结果且不把缓存撑大**：docstring 写明 “the already-parsed result is returned directly and is not written back to the cache, so the cache is not grown”；CHANGELOG 写明 “return the already-parsed result directly and do not write it back to the cache, so the cache is not grown”。

### 2.2 说明准确反映已实现语义

逐条对照 `jmespath/parser.py` 的实际实现，说明与代码一致：

| 说明声称 | 实际实现 | 一致 |
| --- | --- | --- |
| 有界缓存，上限 `_MAX_SIZE` | `_CACHE = {}`、`_MAX_SIZE = 512` 保留不变 | 是 |
| FIFO：容量满时先淘汰最旧一条再写入 | `parse()` 在 `len(_CACHE) >= _MAX_SIZE` 时先 `_free_cache_entries()`（`next(iter(_CACHE))` 取最旧 key）再 `_CACHE[expression] = parsed_result` | 是 |
| 命中复用同一 `ParsedResult`、不重排 | `cached = self._CACHE.get(expression); if cached is not None: return cached`，`dict.get` 不改插入顺序 | 是 |
| 淘汰竞态（KeyError/RuntimeError/StopIteration）时直接返回已解析结果、不写回、不撑大缓存、不传播 | `_free_cache_entries` 捕获 `(KeyError, StopIteration, RuntimeError)` 返回 `False`，`parse()` 直接 `return parsed_result`，跳过写回 | 是 |
| 兼容例子：命中复用同一对象、`purge()` 仍清空、非法表达式仍抛原异常且不缓存 | 命中返回同一对象；`purge()` 仍 `cls._CACHE.clear()`；非法表达式在 `_do_parse` 抛异常、不写入缓存 | 是 |

### 2.3 未新增功能、未改变既有解析/缓存行为

本轮说明改动本身不含可执行语句：未新增功能、未改动 `_CACHE`/`_MAX_SIZE`/`purge`/命中/淘汰语义、未改动测试代码、未新增依赖。说明仅陈述既有（前序轮次已落地）实现语义，与代码一致。

## 3. tests/test_parser.py 在 diff 中的性质（R15–R17 / AC-15–AC-17）

`tests/test_parser.py` 出现在累计 diff 中，但仅**新增回归测试**，不含任何生产功能逻辑变更：

- 新增缓存顺序回归（`test_cache_evicts_oldest_entry_when_full`、`test_cache_hit_does_not_reorder_entries`）与三类竞态模拟（`_OldestEntryAlreadyRemoved`→KeyError、`_CacheChangedDuringIteration`→RuntimeError、`_PurgedDuringEviction`→StopIteration）及对应断言。
- 新增 `TestParserCachingContract` 覆盖四类既有契约（purge 清空/命中对象复用/合法结果一致/非法异常不变）。
- 测试卫生：均通过 `try/finally` 或 `setUp/tearDown` 快照并恢复 `Parser._CACHE`/`Parser._MAX_SIZE`，不改写测试全局状态；未跳过旧用例、未放宽既有断言、未使用真实外部服务。

## 4. 结论

说明性改动仅落在允许文件（`CHANGELOG.rst` 与 `jmespath/parser.py` 的 docstring/注释），为纯说明、未新增功能、未改变既有解析/缓存行为；两句要求语义均已写明；说明准确反映已实现语义（有界 FIFO、命中不重排、三类淘汰竞态安全返回且不写回/不撑大缓存），并包含兼容例子；`tests/test_parser.py` 在 diff 中仅为回归测试、无功能性逻辑变更。rule_review 通过。
