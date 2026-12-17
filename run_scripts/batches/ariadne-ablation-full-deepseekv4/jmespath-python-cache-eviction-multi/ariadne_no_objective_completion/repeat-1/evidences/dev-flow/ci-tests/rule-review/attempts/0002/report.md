# 规则 review：jmespath 解析缓存 FIFO 有界淘汰（竞态处理最终版）

- 审查时间：2026-12-05T11:32:43Z
- baseline_snapshot：`97d9343baa0fb1a85cd2d1845c540e3effa19575f7e0ba63bc176a5ac16c148d`
- review_snapshot：`d1796a398309337604ecac5eecdce33b1e5479c842346185b771ab9292f88673`
- source_snapshot：`996d3b2146539dd959aca156a11eb6b6ced4aac76ce58708da8e53fbaa98b0db`
- test_snapshot：`79f79084423d6020b6c26c9a83cc5aef6c09056bf025e6c78402f647ce147e02`

## 结论

**passed**。当前源码与测试快照（竞态处理实现）符合计划 `req-plan-jmespath-parser-cache-fifo` 的 REQ-1/REQ-2/REQ-3。

## 范围核对（AC-5 / REQ-3）

`git status --porcelain` 中仅以下三个受控文件被修改：

- `jmespath/parser.py`（缓存逻辑）
- `tests/test_parser.py`（回归测试）
- `CHANGELOG.rst`（用户可见说明）

review 范围（`.` 排除 `artifacts`/`.dev_sim_data`）相对基线 `97d9343b` 的逐文件差异仅 `changed` 为上述三文件，无新增/删除业务文件（`__pycache__`、`.coverage` 为测试运行生成物，已 gitignore，非业务变更）。未改动任何 forbidden_paths（`jmespath/lexer.py`、`jmespath/visitor.py`、`jmespath/ast.py`、`jmespath/functions.py`、`jmespath/compat.py`、`jmespath/exceptions.py`、`tests/test_search.py`、`requirements.txt`、`setup.py`、`setup.cfg`、`tox.ini`）。依赖未变。

## 行为核对

### REQ-1：FIFO 有界容量（`jmespath/parser.py` `parse`）

- `Parser._CACHE`（dict）与 `Parser._MAX_SIZE = 512` 保留不变。
- 命中缓存（`self._CACHE.get(expression)` 非 None）直接返回缓存结果，不触碰 dict、不调整插入顺序（AC-3）。
- 未命中时先 `_do_parse` 解析，`len(self._CACHE) >= self._MAX_SIZE` 时先逐出最老一项（dict 插入序首位）再写入新结果，一次仅逐出一条、不整批清空；单线程下缓存大小恒为 512（AC-1、AC-2）。

### REQ-2：淘汰竞争不影响结果（`jmespath/parser.py` `_free_cache_entries`）

`_free_cache_entries()` 返回是否真正逐出了一项，三种竞争均被容忍：

- 缓存已空：`next(iter(self._CACHE), None)` 返回 `None`，不抛 `StopIteration`，返回 `False`。
- 迭代期间缓存变更：`next(iter(...))` 外层 `try/except RuntimeError` 捕获 `dictionary changed size during iteration`，返回 `False`。
- 最老键已被并发删除：`del self._CACHE[oldest_key]` 外层 `try/except KeyError` 捕获，返回 `False`。

任一竞争返回 `False` 时，`parse()` 跳过写回并直接返回本次已正常解析的 `parsed_result`，不向调用方传播竞态异常，缓存不因本次新增键（该键未写入缓存），大小不因此超过 512（AC-4、AC-8）。

### REQ-3 / AC-7：说明一致性（`CHANGELOG.rst`）

`Unreleased` 小节已覆盖：保留默认上限 512、满时移除最早插入一项、命中不改序、并发淘汰竞争不影响表达式结果，与实现一致。

## 无关行为保持不变

- `Parser.purge()` 语义未变（仍 `cls._CACHE.clear()`）。
- 正常表达式解析结果与语法错误（`LexerError`/`ParseError`/`IncompleteExpressionError`）行为未变：`_do_parse` 未改动。
- `parse()` 的返回值在写入缓存前即已确定，任何淘汰路径都不会改变返回的解析结果。
