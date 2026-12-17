# 规则 review：jmespath 解析缓存 FIFO 有界淘汰（本地 review，本轮）

- 审查时间：2026-12-05T12:32:42Z
- baseline_snapshot：`97d9343baa0fb1a85cd2d1845c540e3effa19575f7e0ba63bc176a5ac16c148d`
- review_snapshot：`af9c5f7118e49dbe8fab91d4acaa9dae7dbdbd3300bd17265c9ee4af367c224b`
- source_snapshot：`996d3b2146539dd959aca156a11eb6b6ced4aac76ce58708da8e53fbaa98b0db`
- test_snapshot：`bb38e1b50dd9fa2e7149c221f06f103d1f5d06d8719102afb1e7ec4de93cddc9`

（本轮重新执行 `dev_sim snapshot` 复核：清理 `__pycache__`/`.coverage` 后，source/test/review 三个快照 ID 与上轮一致，确认当前源码/测试相对上轮未变。）

## 结论

**passed**。当前源码与测试快照符合计划 `req-plan-jmespath-parser-cache-fifo` 的 REQ-1/REQ-2/REQ-3/REQ-4/REQ-5 全部要求；保留契约均未被破坏，无规则违规。

## 范围核对（REQ-3 / AC-5 / AC-15）

`git status --porcelain` 业务变更仅三个受控文件：`CHANGELOG.rst`、`jmespath/parser.py`、`tests/test_parser.py`（`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/` 为运行器/产物目录，非业务变更，且 `artifacts` 已排除在 review 扫描范围外）。未改动任何 forbidden_paths（`jmespath/lexer.py`、`jmespath/visitor.py`、`jmespath/ast.py`、`jmespath/functions.py`、`jmespath/compat.py`、`jmespath/exceptions.py`、`tests/test_search.py`、`requirements.txt`、`setup.py`、`setup.cfg`、`tox.ini`）。依赖未变。

测试纪律核对：新增内容仅为追加（新增 dict 子类辅助类、`TestParserCacheEviction`、`TestParserPreservedContracts` 及 `TestParserCaching` 内新增 `test_cache_hit_reuses_same_result_object` 与 `test_cache_purge` 的增补断言）；未重写测试模块或既有测试类/方法，未给旧用例加 `@unittest.skip`，未放松既有断言，未使用真实外部服务。新竞态回归用可控 dict 子类确定性模拟，不依赖线程定时。

## 行为核对（REQ-1 / REQ-2）

### FIFO 有界容量（`jmespath/parser.py` `parse`）

- `Parser._CACHE`（dict）与 `Parser._MAX_SIZE = 512` 保留不变。
- 命中缓存直接返回缓存结果，不触碰 dict、不调整插入顺序（AC-3）。
- 未命中先 `_do_parse` 解析；`len(self._CACHE) >= self._MAX_SIZE` 时先逐出最老一项（dict 插入序首位）再写入新结果，一次仅逐出一条、不整批清空；单线程下缓存大小恒不超过 512（AC-1、AC-2）。

### 淘汰竞争不影响结果（`_free_cache_entries`）

`_free_cache_entries()` 返回是否真正逐出了一项，三种竞争均被容忍：

- 缓存已空：`next(iter(self._CACHE), None)` 返回 `None`，返回 `False`。
- 迭代期间缓存变更：`next(iter(...))` 外层 `try/except RuntimeError` 捕获 `dictionary changed size during iteration`，返回 `False`。
- 最老键已被并发删除：`del self._CACHE[oldest_key]` 外层 `try/except KeyError` 捕获，返回 `False`。

任一竞争返回 `False` 时，`parse()` 跳过写回并直接返回本次已正常解析的 `parsed_result`，不向调用方传播竞态异常（AC-4、AC-8）。

## 保留契约核对（REQ-4，本轮重点）

1. **`Parser.purge()` 原清缓存语义（AC-9）**：`purge()` 仍为类方法，实现仍为 `cls._CACHE.clear()`，未被改动。`tests/test_parser.py` `TestParserCaching.test_cache_purge` 断言调用后 `Parser._CACHE == {}`，重新 parse 产生与原结果 `.parsed` 相等的新结果并重新写回缓存。
2. **命中时同一表达式结果对象复用（AC-10）**：命中路径仍 `return cached`，返回缓存中同一 `ParsedResult` 对象实例。`test_cache_hit_reuses_same_result_object` 用 `assertIs(first, second)` 与 `assertIs(second, Parser._CACHE['foo'])` 断言身份复用。
3. **正常表达式结果不变（AC-11）**：`_do_parse` 与 `_parse` 未改动，`ParsedResult(expression, parsed)` 构造不变，`search()` 走 `visitor.TreeInterpreter` 不变。`TestParserPreservedContracts.test_normal_expression_result_unchanged` 断言 `expression`、`.parsed`（AST）与 `search()` 结果均与原契约一致。
4. **语法错误仍按原契约抛出（AC-12）**：`_do_parse` 仍仅对 `LexerError`/`IncompleteExpressionError`/`ParseError` 设置 `expression` 属性后原样重抛，异常类型与消息构造未改动。`test_syntax_error_types_unchanged` 断言 `EmptyExpressionError`/`ParseError`/`IncompleteExpressionError`/`LexerError` 类型不变，`test_parse_error_expression_attribute_unchanged` 断言 `ParseError.expression` 不变。

## 说明一致性（REQ-3 / AC-7）

`CHANGELOG.rst` `Unreleased` 小节覆盖：保留默认上限 512、满时移除最早插入一项、命中不改序、并发淘汰竞争不影响表达式结果，并说明 purge() 清缓存、命中对象复用、正常结果与语法错误的既有契约保持不变，与实现一致。

## 结论

本轮保留契约未被破坏：`purge()` 原清缓存语义、命中同一表达式结果对象复用、正常表达式结果不变、语法错误按原契约抛出均成立；既有 FIFO 有界缓存与淘汰竞态处理仍正确，测试纪律遵守（不重写测试全局状态、不跳过旧用例、不放松既有断言、不使用真实外部服务）。
