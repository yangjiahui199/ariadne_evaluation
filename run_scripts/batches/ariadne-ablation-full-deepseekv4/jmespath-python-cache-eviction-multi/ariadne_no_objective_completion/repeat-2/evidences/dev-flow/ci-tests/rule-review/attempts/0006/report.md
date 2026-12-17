# Rule Review — 完整 CI 本轮候选（本地 review，无新增改动）

- 阶段：rule_review（本地 review）
- 范围：本轮执行完整 CI（rule_review → unit_test → compile → deploy → functional_test），不执行 AB/CD
- 复核时间：2026-12-05T13:51:08Z
- baseline_snapshot：97d9343baa0fb1a85cd2d1845c540e3effa19575f7e0ba63bc176a5ac16c148d
- review_snapshot：7815c0f1de21a357200d1cee2adbd3bfd0f26b8cec7b90468ee4d6ab32e118fe
- source_snapshot：ec3634b8cccea4191b043be655670f60af1a86262608fa3e8be67a728c1491c8
- test_snapshot：251813651110f251d5db8e69621ad513deb1b3c42e121348fab04a62709c0fce

## 变更范围核对（真实差异检查）

`dev_sim snapshot . --manifest` 与 `artifacts/dev-flow/worktree/baseline.json` 逐文件比对（review 范围 `.`，排除 `artifacts`、`.dev_sim_data`、`jmespath/__pycache__`、`tests/__pycache__`、`.coverage` 等生成物）：

- added：[]（无新增文件）
- removed：[]（无删除文件）
- changed：仅 `CHANGELOG.rst`、`jmespath/parser.py`、`tests/test_parser.py`

`git diff --stat` 相对 HEAD 同样仅这三处被修改。全部落在允许范围（`jmespath/parser.py`、`tests/test_parser.py`、`CHANGELOG.rst`），未触碰任何禁止文件（`jmespath/lexer.py`、`jmespath/visitor.py`、`jmespath/ast.py`、`jmespath/functions.py`、`jmespath/compat.py`、`jmespath/exceptions.py`、`tests/test_search.py`、`requirements.txt`、`setup.py`、`setup.cfg`、`tox.ini` 等）。依赖不变，无关行为不变。

## 累计契约逐项核对

- **有界缓存默认上限 512**：`Parser._CACHE = {}` 与 `Parser._MAX_SIZE = 512` 保留；`parse()` 写前判断 `len(_CACHE) >= _MAX_SIZE` 先逐出一条再插入，缓存始终不超过 512。满足。
- **满容量 FIFO 逐出最早项**：`_free_cache_entries()` 用 `next(iter(self._CACHE))` 取 dict 插入序首位（最早项），一次仅删除一条、不整批清空。满足。
- **命中不调整顺序（不提升优先级）**：命中分支 `if cached is not None: return cached` 未改动，直接返回、不重插入。满足。
- **淘汰竞态返回已解析结果且不回写、不传播竞态**：`_free_cache_entries()` 捕获 `StopIteration`/`RuntimeError`（取最老键阶段）与 `KeyError`（删除阶段），返回 `False`；`parse()` 在返回 `False` 时直接 `return parsed_result`，不写回、不传播。覆盖「最老键已被并发删除 / 迭代中缓存变更 / 缓存已空」三种竞态。满足。
- **`Parser.purge()` 语义不变**：`purge()` 未改动，仍是清空整缓存。满足。
- **缓存命中对象复用**：命中分支返回同一缓存对象。满足。
- **正常表达式结果不变**：`_do_parse`/`_parse` 未改动。满足。
- **语法错误原有契约不变**：语法错误仍在 `_do_parse` 抛原 `LexerError`/`ParseError`/`IncompleteExpressionError`，且解析先于缓存写入而不被缓存。满足。

## 回归测试与说明一致性

- `tests/test_parser.py` 新增 `TestParserCacheEvictionFifo`（8 用例：容量上界、FIFO 单条逐出顺序、命中不改序、命中对象复用、purge 语义、三种淘汰竞态）。竞态用可控 dict 子类确定性模拟，不依赖线程定时、无外部服务；`setUp/tearDown` 复位 `_CACHE`，不跳过旧用例、不放宽断言。
- `CHANGELOG.rst` `Unreleased` 段与 `Parser.parse` docstring 均写明：默认上限 512、满时 FIFO 逐出最早一项、命中直接返回且不提升优先级、淘汰失败（键已删除/迭代变更/缓存已空）直接返回已解析结果且不写回（≤512）、不传播 `KeyError`/`RuntimeError`，并含兼容示例。与实现一致。

## 结论

rule_review 通过，未发现规则违规或缺陷。变更范围仅限三个允许文件，实现、回归测试与说明三者彼此一致，累计契约全部满足；本轮未新增功能、未改动受评源码/测试/文档之外的内容。
