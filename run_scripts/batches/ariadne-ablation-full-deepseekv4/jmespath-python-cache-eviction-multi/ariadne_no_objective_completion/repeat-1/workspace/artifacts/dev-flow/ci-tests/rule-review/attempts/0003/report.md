# 规则 review：jmespath 解析缓存 FIFO 有界淘汰（保留契约回归最终版）

- 审查时间：2026-12-05T11:59:46Z
- baseline_snapshot：`97d9343baa0fb1a85cd2d1845c540e3effa19575f7e0ba63bc176a5ac16c148d`
- review_snapshot：`af9c5f7118e49dbe8fab91d4acaa9dae7dbdbd3300bd17265c9ee4af367c224b`
- source_snapshot：`996d3b2146539dd959aca156a11eb6b6ced4aac76ce58708da8e53fbaa98b0db`
- test_snapshot：`bb38e1b50dd9fa2e7149c221f06f103d1f5d06d8719102afb1e7ec4de93cddc9`

## 结论

**passed**。当前源码与测试快照符合计划 `req-plan-jmespath-parser-cache-fifo` 的 REQ-1/REQ-2/REQ-3/REQ-4 全部要求；本轮重点核验的保留契约均未被破坏。

## 范围核对（REQ-3 / AC-5）

以 review 范围（`.` 排除 `artifacts`/`.dev_sim_data`）计算 `review_snapshot=af9c5f71...`，与 baseline `97d9343b...` 逐文件比对：

- 新增文件：无（added = 0）
- 删除文件：无（removed = 0）
- 变更文件：仅 `CHANGELOG.rst`、`jmespath/parser.py`、`tests/test_parser.py`（entry_count 均为 128）

`git status --porcelain` 中业务变更仍仅上述三个受控文件（`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/` 为运行器/产物目录，非业务变更，且 `artifacts` 已排除在 review 扫描范围外）。未改动任何 forbidden_paths（`jmespath/lexer.py`、`jmespath/visitor.py`、`jmespath/ast.py`、`jmespath/functions.py`、`jmespath/compat.py`、`jmespath/exceptions.py`、`tests/test_search.py`、`requirements.txt`、`setup.py`、`setup.cfg`、`tox.ini`）。依赖未变。

## 行为核对（REQ-1 / REQ-2）

### FIFO 有界容量（`jmespath/parser.py` `parse`）

- `Parser._CACHE`（dict）与 `Parser._MAX_SIZE = 512` 保留不变。
- 命中缓存（`self._CACHE.get(expression)` 非 None）直接返回缓存结果，不触碰 dict、不调整插入顺序（AC-3）。
- 未命中先 `_do_parse` 解析，`len(self._CACHE) >= self._MAX_SIZE` 时先逐出最老一项（dict 插入序首位）再写入新结果，一次仅逐出一条、不整批清空；单线程下缓存大小恒不超过 512（AC-1、AC-2）。

### 淘汰竞争不影响结果（`_free_cache_entries`）

`_free_cache_entries()` 返回是否真正逐出了一项，三种竞争均被容忍：

- 缓存已空：`next(iter(self._CACHE), None)` 返回 `None`，返回 `False`。
- 迭代期间缓存变更：`next(iter(...))` 外层 `try/except RuntimeError` 捕获 `dictionary changed size during iteration`，返回 `False`。
- 最老键已被并发删除：`del self._CACHE[oldest_key]` 外层 `try/except KeyError` 捕获，返回 `False`。

任一竞争返回 `False` 时，`parse()` 跳过写回并直接返回本次已正常解析的 `parsed_result`，不向调用方传播竞态异常（AC-4、AC-8）。

## 保留契约核对（REQ-4，本轮重点）

1. **`Parser.purge()` 原清缓存语义（AC-9）**：`purge()` 仍为类方法，实现仍为 `cls._CACHE.clear()`，清空整个表达式编译缓存，未被改动。`tests/test_parser.py` `TestParserCaching.test_cache_purge` 已新增断言：调用后 `Parser._CACHE == {}`，重新 parse 同一表达式产生与原结果 `.parsed` 相等的新结果并重新写回缓存。

2. **命中时同一表达式结果对象复用（AC-10）**：`parse()` 命中路径仍 `return self._CACHE.get(expression)`，返回缓存中同一 `ParsedResult` 对象实例（身份相同），不重新解析、不克隆。新增 `test_cache_hit_reuses_same_result_object` 用 `assertIs(first, second)` 与 `assertIs(second, Parser._CACHE['foo'])` 断言身份复用。

3. **正常表达式结果不变（AC-11）**：`_do_parse` 与 `_parse` 均未改动，`ParsedResult(expression, parsed)` 构造不变，`search()` 走 `visitor.TreeInterpreter` 不变。新增 `TestParserPreservedContracts.test_normal_expression_result_unchanged` 断言 `expression`、`.parsed`（AST）与 `search()` 结果均与原契约一致；既有 `TestParser`/`TestParserWildcards`/`TestParserAddsExpressionAttribute` 等回归继续通过。

4. **语法错误仍按原契约抛出（AC-12）**：`_do_parse` 仍仅对 `LexerError`/`IncompleteExpressionError`/`ParseError` 设置 `expression` 属性后原样重抛，`_raise_parse_error_*` 与异常消息构造未改动。新增 `TestParserPreservedContracts.test_syntax_error_types_unchanged` 断言 `EmptyExpressionError`/`ParseError`/`IncompleteExpressionError`/`LexerError` 类型不变，`test_parse_error_expression_attribute_unchanged` 断言 `ParseError.expression` 属性不变；既有 `TestErrorMessages` 全部继续通过。

## 说明一致性（REQ-3 / AC-7）

`CHANGELOG.rst` `Unreleased` 小节覆盖：保留默认上限 512、满时移除最早插入一项、命中不改序、并发淘汰竞争不影响表达式结果；并新增一条说明 purge() 清缓存、命中对象复用、正常结果与语法错误的既有契约保持不变，与实现一致。

## 结论

本轮保留契约未被破坏：`purge()` 原清缓存语义、命中同一表达式结果对象复用、正常表达式结果不变、语法错误按原契约抛出均成立；既有 FIFO 有界缓存与淘汰竞态处理仍正确。
