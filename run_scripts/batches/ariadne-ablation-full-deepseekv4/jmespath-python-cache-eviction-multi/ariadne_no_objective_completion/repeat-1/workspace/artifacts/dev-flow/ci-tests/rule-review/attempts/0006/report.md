# 规则 review：jmespath 解析缓存 FIFO 有界淘汰（完整 CI 前本地 review）

- 审查时间：2026-12-05T13:32:00Z
- baseline_snapshot：`97d9343baa0fb1a85cd2d1845c540e3effa19575f7e0ba63bc176a5ac16c148d`
- review_snapshot：`354379f24c2de82367f9f258cf86fb874c95a3514b0ce32ec0935eaa061f9e34`
- source_snapshot：`abd1e49a63a6f688efcaaa486c779339f71c07845530f55db1e36ca88f75c8b9`
- test_snapshot：`bb38e1b50dd9fa2e7149c221f06f103d1f5d06d8719102afb1e7ec4de93cddc9`

（本轮重新执行 `dev_sim snapshot` 复核：source/test/review 三个快照 ID 与 `artifacts/dev-flow/implementations/implementation.json` 与 `ci-tests/ci.json` 当前记录一致。source 使用 `--exclude jmespath/__pycache__`，test 使用 `--exclude tests/__pycache__`，review 使用 `--exclude artifacts --exclude .dev_sim_data --exclude jmespath/__pycache__ --exclude tests/__pycache__`，均排除编译/运行生成物。确认审查对象为当前最终有效源码/测试，本轮仅执行完整 CI，未对源码/测试/文档做任何改动。）

## 结论

**passed**。当前源码与测试快照符合计划 `req-plan-jmespath-parser-cache-fifo` 的 REQ-1/REQ-2/REQ-3/REQ-4/REQ-5/REQ-6 全部要求；说明更新仅限文档、未新增功能，保留契约均未被破坏，无规则违规。

## 范围核对（REQ-3 / AC-5）

`git status --porcelain` 业务变更仅三个受控文件：`CHANGELOG.rst`、`jmespath/parser.py`、`tests/test_parser.py`（`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/` 为运行器/产物目录，非业务变更，且 `artifacts` 已排除在 review 扫描范围外）。未改动任何 forbidden_paths（`jmespath/lexer.py`、`jmespath/visitor.py`、`jmespath/ast.py`、`jmespath/functions.py`、`jmespath/compat.py`、`jmespath/exceptions.py`、`tests/test_search.py`、`requirements.txt`、`setup.py`、`setup.cfg`、`tox.ini`）。依赖未变。

## 实现核对（REQ-1 / REQ-2）

- `Parser._CACHE`（dict）与 `Parser._MAX_SIZE = 512` 保留不变；命中直接返回缓存结果不调整插入顺序（`cached = self._CACHE.get(expression)`；`if cached is not None: return cached`）。
- 未命中先解析；`len(self._CACHE) >= self._MAX_SIZE` 时先调用 `_free_cache_entries()` 逐出最老一项再写入 `self._CACHE[expression] = parsed_result`，一次仅一条、不整批清空（AC-1/AC-2/AC-3）。
- `_free_cache_entries()` 返回是否真正逐出一项：`next(iter(self._CACHE), None)` 容忍空缓存；`except RuntimeError` 容忍迭代期间变更；`del ... except KeyError` 容忍最老键已被并发删除。任一竞争返回 `False`，`parse()` 跳过写回并直接返回本次已正常解析的结果，竞态不传播、缓存不撑大（AC-4/AC-8）。

## 说明与保留契约核对（REQ-6 / AC-7 / AC-17 / REQ-4）

- `Parser.parse` docstring 与 `CHANGELOG.rst` 均覆盖：FIFO 有界缓存默认上限 512；命中不提升优先级（不改插入顺序）；容量满仅淘汰最早插入一项（一次仅移除一项、不整批清空）；淘汰失败（KeyError/RuntimeError/缓存已空）直接返回已解析结果、不写回、不撑大缓存；并给出边界与兼容示例（缓存上界 512、600 个互异表达式仅保留最近 512 条、命中复用同一对象、既有契约不受影响）。
- `Parser.purge()` 仍为类方法且实现仍为 `cls._CACHE.clear()`（AC-9）；命中路径返回缓存中同一 `ParsedResult` 对象（AC-10）；`_do_parse` 与 `_parse` 未改，正常结果与语法错误契约不变（AC-11/AC-12）。

## 测试纪律核对（REQ-5 / AC-15）

新增内容仅为追加（`_DeletedKeyRaceCache`/`_IterationRaceCache`/`_EmptyRaceCache` 三个可控 dict 子类、`TestParserCacheEviction`、`TestParserPreservedContracts`，以及 `TestParserCaching` 内的增补断言）；未重写测试模块或既有测试类/方法，未给旧用例加 `@unittest.skip`，未放松既有断言，未使用真实外部服务。竞态回归用可控 dict 子类确定性模拟，不依赖线程定时。

## 结论

当前候选仅修改 `jmespath/parser.py`（缓存逻辑 + 用户可见 docstring）、`tests/test_parser.py`（回归追加）、`CHANGELOG.rst`（说明），无 forbidden_paths 改动、依赖不变、无关解析行为不变；FIFO 有界淘汰与淘汰竞态安全符合 REQ-1/REQ-2；四项既有契约（purge()/命中对象复用/正常结果/语法错误）保持；测试纪律遵守。规则 review 通过，可进入 unit_test。
