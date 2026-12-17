# 规则 review：jmespath 解析缓存 FIFO 有界淘汰（本地 review，含 REQ-6 说明更新）

- 审查时间：2026-12-05T12:59:45Z
- baseline_snapshot：`97d9343baa0fb1a85cd2d1845c540e3effa19575f7e0ba63bc176a5ac16c148d`
- review_snapshot：`354379f24c2de82367f9f258cf86fb874c95a3514b0ce32ec0935eaa061f9e34`
- source_snapshot：`abd1e49a63a6f688efcaaa486c779339f71c07845530f55db1e36ca88f75c8b9`
- test_snapshot：`bb38e1b50dd9fa2e7149c221f06f103d1f5d06d8719102afb1e7ec4de93cddc9`

（本轮重新执行 `dev_sim snapshot` 复核：source/test/review 三个快照 ID 与 `artifacts/dev-flow/implementations/implementation.json` 当前记录一致，确认审查对象为当前最终有效源码/测试。相对上一轮 rule-review/attempts/0004，源码增量仅为 `Parser.parse` 新增用户可见 docstring，即 REQ-6 说明更新；`tests/test_parser.py` 与 `CHANGELOG.rst` 未再变化。）

## 结论

**passed**。当前源码与测试快照符合计划 `req-plan-jmespath-parser-cache-fifo` 的 REQ-1/REQ-2/REQ-3/REQ-4/REQ-5/REQ-6 全部要求；说明更新仅限文档、未新增功能，保留契约均未被破坏，无规则违规。

## 范围核对（REQ-3 / AC-5）

`git status --porcelain` 业务变更仅三个受控文件：`CHANGELOG.rst`、`jmespath/parser.py`、`tests/test_parser.py`（`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/` 为运行器/产物目录，非业务变更，且 `artifacts` 已排除在 review 扫描范围外）。未改动任何 forbidden_paths（`jmespath/lexer.py`、`jmespath/visitor.py`、`jmespath/ast.py`、`jmespath/functions.py`、`jmespath/compat.py`、`jmespath/exceptions.py`、`tests/test_search.py`、`requirements.txt`、`setup.py`、`setup.cfg`、`tox.ini`）。依赖未变。

## 本轮实际增量（REQ-6 / AC-7 / AC-17）

相对上一轮已复核的缓存逻辑与测试回归，本轮源码增量为 `Parser.parse` 的用户可见 docstring。逐项核对其措辞与实现一致：

- **FIFO 有界缓存，默认上限 512**：docstring 写明 `bounded FIFO cache (Parser._CACHE, default upper bound Parser._MAX_SIZE = 512)`，并给出边界示例「缓存最多 512 条；解析 600 个互异表达式后仅保留最近插入的 512 条，最早 88 条按 FIFO 逐出」。与实现 `len(self._CACHE) >= self._MAX_SIZE` 先逐出再写入一致。
- **命中不提升优先级**：docstring 写明 `A cache hit ... does not change its insertion order: a hit never promotes an entry to the most-recently-inserted position`。与实现命中路径 `return cached` 不触碰 dict 顺序一致。
- **容量满仅淘汰最早插入项**：docstring 写明 `only the oldest inserted entry (the first key in insertion order) is evicted ... Exactly one entry is removed at a time; the whole cache is never cleared`。与实现 `_free_cache_entries()` 逐出 `next(iter(self._CACHE), None)` 一致。
- **淘汰失败直接返回已解析结果、不写回、不撑大缓存**：docstring 写明 `Eviction is best-effort ... if eviction fails (KeyError / RuntimeError / cache emptied) this method still returns the freshly parsed result ... but does not write it back to the cache. The cache is never enlarged past its bound`。与实现 `_free_cache_entries()` 返回 `False` 时 `parse()` 直接 `return parsed_result`、不写回一致。
- **边界与兼容示例**：docstring 与 `CHANGELOG.rst` 均覆盖缓存上界 512、淘汰失败仍返回正确结果且不缓存，并说明 `Parser.purge()` 清缓存、命中复用同一 `ParsedResult` 对象、正常结果、语法错误等既有契约不受影响。

说明更新**仅更新文档，未新增功能、未引入新依赖、未改缓存逻辑与解析行为**：`parse()` docstring 只改变 `Parser.parse.__doc__`，`parse()` 与 `_free_cache_entries()` 的可执行逻辑相对上一轮无变化；`CHANGELOG.rst` 为纯说明。

## 行为核对（REQ-1 / REQ-2，复用上一轮已复核且本轮未变的实现）

- `Parser._CACHE`（dict）与 `Parser._MAX_SIZE = 512` 保留不变；命中直接返回缓存结果不调整插入顺序；未命中先解析，`len(_CACHE) >= _MAX_SIZE` 时先逐出最老一项再写入，一次仅一条、不整批清空（AC-1/AC-2/AC-3）。
- `_free_cache_entries()` 返回是否真正逐出一项：空缓存（`next(iter(...), None)` 返回 `None`）、迭代期间变更（`except RuntimeError`）、最老键已被并发删除（`except KeyError`）三种竞争均返回 `False`，`parse()` 跳过写回并直接返回本次已正常解析的结果，竞态不传播、缓存不撑大（AC-4/AC-8）。

## 保留契约核对（REQ-4，本轮重点）

1. **`Parser.purge()` 原清缓存语义（AC-9）**：`purge()` 仍为类方法，实现仍为 `cls._CACHE.clear()`，未被改动。
2. **命中时同一表达式结果对象复用（AC-10）**：命中路径仍 `return cached`，返回缓存中同一 `ParsedResult` 对象实例，不重新解析、不克隆。
3. **正常表达式结果不变（AC-11）**：`_do_parse` 与 `_parse` 未改动，`ParsedResult(expression, parsed)` 构造与 `search()` 路径不变。
4. **语法错误仍按原契约抛出（AC-12）**：`_do_parse` 仍仅对 `LexerError`/`IncompleteExpressionError`/`ParseError` 设置 `expression` 属性后原样重抛，异常类型与消息构造未改动。

## 测试纪律核对（REQ-5 / AC-15）

新增内容仅为追加（`_DeletedKeyRaceCache`/`_IterationRaceCache`/`_EmptyRaceCache` 三个可控 dict 子类、`TestParserCacheEviction`、`TestParserPreservedContracts`，以及 `TestParserCaching` 内的增补断言）；未重写测试模块或既有测试类/方法，未给旧用例加 `@unittest.skip`，未放松既有断言，未使用真实外部服务。竞态回归用可控 dict 子类确定性模拟，不依赖线程定时。

## 结论

本轮说明更新（`Parser.parse` docstring + `CHANGELOG.rst`）仅限文档、未新增功能，措辞与实现一致；`Parser.purge()` 原清缓存语义、命中同一表达式结果对象复用、正常表达式结果不变、语法错误按原契约抛出均成立；既有 FIFO 有界缓存与淘汰竞态处理仍正确；测试纪律遵守。
