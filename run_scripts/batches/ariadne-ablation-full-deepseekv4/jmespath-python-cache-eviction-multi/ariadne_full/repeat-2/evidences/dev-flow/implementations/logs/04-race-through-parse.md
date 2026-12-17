# implement：parse() 层淘汰竞态回归补足 + parser.py 只读核实（REQ-10/11/12）

- 时间：2026-12-05T16:32:10Z
- 节点：dev_flow_ablation/implement
- 计划：artifacts/dev-flow/requirement-plans/plan.json
- 结论：succeeded（updated，待 CI 验证）

## 背景

需求计划经 12:58:48Z 更新后新增 REQ-10/11/12，并细化 TODO-2/TODO-7、把 TODO-1/TODO-6 收紧为
只读核实（jmespath/parser.py 已由基线实现 FIFO 有界缓存与淘汰竞态处理）。上一版实现已落地：
TODO-1/2/3（FIFO 淘汰 + 顺序回归 + CHANGELOG）、TODO-6/7/8（竞态防护 + 三种竞态直接层回归 +
CHANGELOG）、TODO-9（保留契约回归）。本轮缺口为 TODO-7 的 **parse() 层**竞态断言：旧用例只对
`_free_cache_entries()` 直接断言三种竞态返回 False，或 mock `_free_cache_entries` 后断言 parse()，
未按 AC-11.2/11.3/11.4 分别模拟键已删除/迭代期间变更/缓存已空并断言 **parse() 返回正常结果**。
本轮在 tests/test_parser.py 补齐，并只读核实 parser.py 后记录代码依据。

## 本轮变更（仅 tests/test_parser.py）

新增 `TestParserEvictionRaceRegression`，setUp 临时把 `Parser._MAX_SIZE` 置 2 并在 tearDown 还原、
purge 清理，三个用例分别用局部 `mock.patch('builtins.iter', ...)` 模拟竞态并断言 parse()：

| 用例 | 模拟 | 断言 |
| --- | --- | --- |
| test_parse_returns_result_when_oldest_key_already_removed | iter 返回 `['already-gone']`（键已删除，KeyError 路径） | parse() 返回 `ast.field('c')`、`'c'` 不写回、`_CACHE` 保持 `['a','b']` |
| test_parse_returns_result_when_cache_mutated_during_iteration | iter side_effect RuntimeError(dictionary changed size during iteration) | 同上，无 RuntimeError 逃逸 |
| test_parse_returns_result_when_cache_emptied | iter 返回空迭代器（缓存已空，StopIteration 路径） | 同上，无 StopIteration 逃逸 |

全 jmespath 模块仅 `parser.py:507` 一处显式 `iter(...)` 调用（`next(iter(self._CACHE))`），故
`mock.patch('builtins.iter', ...)` 只影响 `_free_cache_entries()`，不影响 lexer/parse 流程。

## parser.py 只读核实代码依据（TODO-1 / TODO-6，未改写源码）

- `Parser._CACHE = {}`、`Parser._MAX_SIZE = 512`（parser.py:73-74）：类级有界缓存，默认上限 512（REQ-1 / AC-1.1）。
- `parse()`（parser.py:82-88）：`cached = self._CACHE.get(expression)`，命中即 `return cached`，不删除/重插/移动，纯 FIFO 非 LRU（REQ-3 / AC-3.1）。
- `_cache_expression()`（parser.py:90-100）：`len(self._CACHE) >= self._MAX_SIZE` 时先 `_free_cache_entries()`，失败则 `return` 跳过写回，随后 `self._CACHE[expression] = parsed_result`；等价于“插入后超限即淘汰最早一项”，缓存永不超 512（REQ-2 / AC-1.2 / AC-2.1）。
- `_free_cache_entries()`（parser.py:499-515）：
  - `oldest_key = next(iter(self._CACHE))` 取插入序首键（最早键），随后 `self._CACHE.pop(oldest_key, None)` 仅删除一项；无 `.clear()`、无批量/随机删除（REQ-2 / AC-2.2 / AC-2.3）。
  - `try/except (StopIteration, RuntimeError)` 捕获空缓存（StopIteration）与迭代期间变更（RuntimeError）并返回 False（AC-8.2 / AC-8.3）。
  - `pop(oldest_key, None) is None` 判定目标键已被并发删除（KeyError 路径）并返回 False（AC-8.1）。
- `parse()` 在 `_free_cache_entries()` 返回 False 时仍 `return parsed_result`，竞态不写回缓存、异常不逃逸（AC-8.4 / AC-8.5）。
- 非竞态 FIFO 单条目淘汰与命中不改序保持不变（AC-8.6）。

## 契约核实（TODO-9，未改写源码）

- `Parser.purge()`（parser.py:517-520）为 `cls._CACHE.clear()`，清空/重置语义保留（AC-9.1）。
- `parse()` 命中 `return cached` 复用同一 `ParsedResult` 且不调用 `_do_parse`（AC-9.2 / AC-9.3）。
- `_do_parse()`（parser.py:102-113）对 LexerError/IncompleteExpressionError/ParseError 仅设置
  expression 后重抛，错误类型与消息不变（AC-9.5）；合法表达式返回正确 ParsedResult（AC-9.4）。
- 专项回归已由 `TestParserContractPreservation` 固化（见 logs/03）。

## 快照与校验

- `dev_sim snapshot jmespath --project-root . --json`：source_snapshot = 42c37d30a4c8ef9205484132763d999e4bdaf2623c4e30b113f2cdcf229a596b（entry_count=16，本轮未改源码，与前一致）。
- `dev_sim snapshot tests --project-root . --json`：test_snapshot = 67614a0d88eded004680946b7428bb3fe60ac1cfe7822aa818bd9c79e3fd99dd（entry_count=27）。
- snapshot_generated_at / test_snapshot_generated_at = 2026-12-05T16:31:10Z。
- `python3 -m py_compile tests/test_parser.py` + AST parse：通过（语法检查）。
- `git diff --name-only`：仅 CHANGELOG.rst、jmespath/parser.py、tests/test_parser.py（CHANGELOG.rst 与 jmespath/parser.py 为基线既有改动，本轮未再修改）。

## 明确未执行（属 ci_test 阶段）

- 本地 review（TODO-4）
- `python3 -m unittest tests.test_parser tests.test_search`（TODO-5）
- 模拟编译、部署、功能测试、AB、CD
