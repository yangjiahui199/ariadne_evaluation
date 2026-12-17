# rule_review 报告（attempts/0003）

## 审查范围

对当前工作树相对基线 `0f939d14` 的实际变更做本地 review。`git status` / `git diff --stat` 显示仅三个允许文件被修改：

- `jmespath/parser.py`
- `tests/test_parser.py`
- `CHANGELOG.rst`

未改动 `setup.py` / `pyproject.toml` / `requirements*.txt` / `tox.ini` 或任何其他模块，符合 REQ-5 / AC-5.1。依赖清单与公开 API 不变（`import random` 的移除位于允许文件 `jmespath/parser.py` 内，且全文已确认无 `random` 引用，非依赖清单变更）。

## 四类契约审查（本次任务验收重点）

### 1. `Parser.purge()` 清空/重置语义不变

`purge()` 仍为 `@classmethod`，实现保持 `cls._CACHE.clear()`，本 diff 未触碰该方法。purge 后 `_CACHE` 长度归零，随后重解析同一表达式得到内容正确的新 `ParsedResult` 并重新写入缓存。

- 代码依据：`jmespath/parser.py` `purge()`（未变更）。
- 回归：`TestParserCaching.test_cache_purge`（既有）与 `TestParserContractPreservation.test_purge_clears_and_resets_cache`（新增）均通过。AC-9.1。

### 2. 缓存命中复用同一已解析结果对象且不重复解析

`parse()` 命中路径保持 `cached = self._CACHE.get(expression); if cached is not None: return cached`，直接返回缓存中的同一 `ParsedResult` 实例，不重新解析、不复制、不改动缓存顺序。

- 代码依据：`jmespath/parser.py` `parse()` 命中分支（未变更语义）。
- 回归：`TestParserContractPreservation.test_cache_hit_reuses_same_parsed_result_object`（`assertIs` 身份相等）与 `test_cache_hit_does_not_reparse`（`mock.patch.object(..., '_do_parse', wraps=...)` 断言 `call_count == 1`）均通过。AC-9.2 / AC-9.3。

### 3. 正常表达式返回正确结果

`_do_parse()` → `_parse()` → `ParsedResult(expression, parsed)` 链路未变；`search()` 由 `TreeInterpreter` 执行 AST，行为未变。

- 回归：`TestParserContractPreservation.test_valid_expression_returns_correct_result`（`foo.bar` 解析为 `subexpression([field('foo'), field('bar')])` 且 `search` 返回 `'correct'`）通过；`tests.test_search` 全部通过。AC-9.4。

### 4. 非法表达式按原有方式抛语法错误

`_do_parse()` 仍捕获 `LexerError` / `IncompleteExpressionError` / `ParseError`，设置 `expression` 后原样 re-raise，异常类型与消息不变。

- 回归：`TestParserContractPreservation.test_invalid_expressions_raise_original_errors` 断言 `foo]baz` 抛 `ParseError`、`length(@,` 抛 `IncompleteExpressionError`、`foo."bar` 抛 `LexerError`，通过。AC-9.5。

## 有界 FIFO 缓存与淘汰竞态审查（REQ-1..REQ-8）

| 审查项 | 结论 | 依据 |
| --- | --- | --- |
| 默认上限 512 保持 | 通过 | `_MAX_SIZE = 512` 与类级 `_CACHE = {}` 未改。AC-1.1。 |
| 容量满仅淘汰最早一项（FIFO） | 通过 | 每次超限仅 `next(iter(_CACHE))` 删除插入序首键一个，无 `clear()` / 随机 / 批量删除；整体清空仅由公开 `purge()` 触发。AC-2.1 / AC-2.2 / AC-2.3。 |
| 命中不改序（纯 FIFO 非 LRU） | 通过 | 命中直接 `return cached`，不删除 / 重插 / 移动。AC-3.1。 |
| 缓存仅属优化、竞争不影响结果 | 通过 | 淘汰失败时 `parse()` 仍返回已解析结果，命中与重解析 `parsed` 等价。AC-4.x。 |
| 目标键已被并发删除 | 通过 | `self._CACHE.pop(oldest_key, None)` 返回 `None`（缓存从不存 `None`）时返回 `False`，`_cache_expression` 跳过写回，无 `KeyError`。AC-8.1 / AC-8.4 / AC-8.5。 |
| 迭代期间缓存变更 | 通过 | `next(iter(_CACHE))` 抛 `RuntimeError`（`dictionary changed size during iteration`）被 `except (StopIteration, RuntimeError)` 捕获返回 `False`。AC-8.2。 |
| 缓存已空 | 通过 | 空 dict 上 `next(iter(...))` 抛 `StopIteration`，被捕获返回 `False`。AC-8.3。 |
| 竞态下不写回且不传播 | 通过 | 三种竞态均使 `_free_cache_entries()` 返回 `False`，`_cache_expression` 直接 `return` 不写 `_CACHE`；`parse()` 始终返回 `parsed_result`。AC-8.4 / AC-8.5。 |
| 竞态不破坏既有 FIFO 有界行为 | 通过 | 非竞态路径仍上限 512、满仅淘汰最早一项、命中不改序；新增回归全部通过。AC-8.6。 |
| 回归测试正确性 | 通过 | 新测试用 `try/finally` 恢复 `_MAX_SIZE` 并 `purge()`；竞态用例用 `mock` 确定性模拟三种异常，断言返回 `False`、不写回、无异常逃逸。 |

## 非阻塞观察

`_cache_expression` 采用“先检查后写入”：多线程在缓存处于 `_MAX_SIZE - 1` 时同时未命中并写入，理论上可令缓存稳态出现 `_MAX_SIZE + 1` 的极小过冲（后续每次写入仍只淘汰一项，故有界、不会无限增长，且缓存仅属优化、结果始终正确）。该点不在 REQ-8 三类竞态范围内，不违反“无解除上界 / 无无限增长路径”的 AC 语义，不阻塞本次 review。

## 结论

四类契约（`purge()` 清空/重置、命中复用同一对象且不重复解析、正常表达式正确结果、非法表达式原样抛语法错误）均保持不变；FIFO 有界缓存、默认上限 512、满仅淘汰最早一项、命中不改序未被破坏；三类淘汰竞态均返回正常解析结果、不回写缓存、不把竞态传播给调用方；变更严格限定三个允许文件，依赖与不相关行为不变。rule_review **passed**。

## 快照

- baseline_snapshot（HEAD `0f939d14`）：`adfc0f769a8cd9d4b57ca8d7c460bb287cbe7f6462fd7ddf6c1007eb4a4a03fe`
- review_snapshot（当前工作树 review 范围，70 项）：`33312a5a63ceaee8a8cb7d4fbfbc200bffa08cb2503280eda22da163fd3194b7`
- source_snapshot（`jmespath`，16 项）：`42c37d30a4c8ef9205484132763d999e4bdaf2623c4e30b113f2cdcf229a596b`
- snapshot_generated_at：`2026-12-05T12:37:14Z`
