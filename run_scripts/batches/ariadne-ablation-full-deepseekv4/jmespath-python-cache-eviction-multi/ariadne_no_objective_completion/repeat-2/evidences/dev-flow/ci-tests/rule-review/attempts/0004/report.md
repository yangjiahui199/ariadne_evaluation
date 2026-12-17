# Rule Review — REQ-7 Parser.parse cache 文档更新（本地 review）

- 阶段：rule_review（本地 review）
- 范围：本轮仅 review + UT，不执行 compile/deploy/functional_test/AB/CD
- 复核时间：2026-12-05T13:29:00Z

## 变更范围核对

`git diff` 与工作树状态核对：仅以下 3 个文件被修改，全部落在允许范围内。

- `jmespath/parser.py`
- `tests/test_parser.py`
- `CHANGELOG.rst`

未改动依赖/构建配置（`requirements.txt`、`setup.py`、`setup.cfg`、`tox.ini`、`.coveragerc`），未改动 `tests/test_search.py` 等禁止文件。工作树未跟踪目录（`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/`）为工具链与产物，非本次代码变更。

## REQ-7 文档说明核对（AC-21/22/23/24）

- **AC-21**：`Parser.parse` docstring 与 `CHANGELOG.rst` 的 `Unreleased` 段均写明 cache 新行为与边界：保留默认上限 512、满时 FIFO 逐出最早插入一项（不整批清空）、命中直接返回缓存结果；并明确 FIFO 命中不提升优先级（不调整插入顺序、不移动到最新位置）。满足。
- **AC-22**：两处均写明淘汰失败时直接返回本次已解析结果且不把缓存撑大：不写回 `_CACHE`、缓存不超过默认上限 512，覆盖「最老键已被并发删除 / 迭代期间缓存变更（RuntimeError）/ 缓存已空」三种竞态，且不传播 `KeyError`/`RuntimeError`。满足。
- **AC-23**：两处均含兼容示例：缓存命中复用同一缓存对象（`p.parse('foo') is p.parse('foo')`）与淘汰失败后再次解析等价（`first.parsed == second.parsed`），与实现一致。满足。
- **AC-24**：REQ-7 的变更记录（`chg-jmespath-parser-cache-docs-req7`）仅涉及 `jmespath/parser.py` 的 docstring/注释与 `CHANGELOG.rst`，未新增功能、未改动缓存逻辑或解析行为。满足。

补充说明：工作树相对 HEAD 的整体 diff 同时包含 REQ-1/2/4（TODO-1）的缓存逻辑改动（`parse()` 写前逐出判断、`_free_cache_entries()` 的 try/except 返回布尔）与 REQ-5/6（TODO-2）的回归测试，这些属于本轮之前的实现轮次，是 REQ-7 文档所描述的对象；REQ-7 本轮本身只做说明更新。文档描述与代码行为一致。

## 既有契约不变核对（REQ-5 / AC-11..14）

- `_CACHE = {}` 与 `_MAX_SIZE = 512` 保留；有界缓存上限 512 不变。
- `Parser.purge()` 方法未改动，仍是唯一显式清空入口；purge 后再次解析等价。
- 缓存命中返回同一对象：`parse()` 的 `if cached is not None: return cached` 未改动，对象复用保持。
- 满容量 FIFO 逐出最早一项、命中不调整顺序保持。
- 淘汰竞态返回已解析结果且不回写不传播保持。
- 正常表达式解析路径 `_do_parse`/`_parse` 未改动，结果不变。
- 语法错误行为不变：`LexerError`/`ParseError`/`IncompleteExpressionError` 仍按原异常抛出且不缓存（docstring 明确）。

## 测试回归核对

`tests/test_parser.py` 新增 `TestParserCacheEvictionFifo` 的 8 个用例覆盖容量上界、FIFO 单条逐出顺序、命中不改序、命中对象复用、`purge()` 语义、以及 AC-8/9/10 的三种淘汰竞态（`RacingCache`/`ChangingCache`/`EmptyingCache`，确定性 dict 子类模拟，不依赖线程定时）。`setUp/tearDown` 复位 `_CACHE` 隔离状态，不跳过旧用例、不放宽断言、无外部服务。

## 结论

rule_review 通过，未发现规则违规。变更范围仅限三个允许文件，REQ-7 文档说明完整、准确，与实现一致，既有契约保持不变。
