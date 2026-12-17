# rule_review 报告（attempt 0006）

- 阶段：rule_review（T9 完整 CI 的重新 review）
- 本轮任务：对已通过本地验收（T8）的最新候选执行完整 CI；重新 review（rule_review），核对允许目录/禁止文件/本轮无源码测试文档改动；不新增功能、不改受评源码/测试/文档、不动原始基线。
- 对照基线：`artifacts/dev-flow/worktree/baseline.json`（baseline_snapshot `adfc0f769a8cd9d4b57ca8d7c460bb287cbe7f6462fd7ddf6c1007eb4a4a03fe`，未改动）
- 当前 review_snapshot：`9852faa1026bd277a8d351e90c255fa0312a9b2bd545096d9e1cc87e80733943`（entry_count 59）
- 当前 source_snapshot：`d4f0247d980cf0408df181783c8d7778a86b1a966d0f28afe60d97919bf10389`（entry_count 13）
- 当前 test_snapshot：`62fd142456d951e1576a2a2579374f3c1f6511337dadd223bfa9ca78ea0de6e1`（entry_count 24）
- 快照生成时间：`2026-11-27T22:25:36Z`
- 结论：passed

## 0. 快照范围说明（R25 / AC-25）

本轮按与 T8 相同的快照范围（`artifacts/dev-flow/worktree/scope.json`：business_root=`.`，source=`jmespath, setup.py, setup.cfg, requirements.txt, tox.ini, .coveragerc`，test=`tests`，review=`.`）重新计算 T9 快照，并排除编译产物（`__pycache__`、`*.pyc`、`*.pyo`）、缓存（`.coverage`、`.pytest_cache`）、临时测试环境与报告。

实测核验（原始命令与输出已保存在本轮 attempt 与 logs）：

| 范围 | 排除编译产物后（本轮 T9 采用） | 含 `.pyc` 编译产物时 |
| --- | --- | --- |
| source | `d4f0247d…`（entry_count 13） | `8c9f036f…`（entry_count 21） |
| test | `62fd1424…`（entry_count 24） | `93cca3af…`（entry_count 27） |
| review | `9852faa1…`（entry_count 59） | 混入 `.coverage`/`.pyc` 后 entry_count 增长 |

历史记录（`ci-tests/results.jsonl` 第 4/5 行）中的 T8 `source_snapshot=8c9f036f…`、`test_snapshot=93cca3af…` 是在 `jmespath/__pycache__`、`tests/__pycache__` 中已存在 `.pyc` 编译产物时计算得到的（含编译产物快照）；本轮按任务要求排除编译产物/缓存/报告后得到确定性且可复现的 `d4f0247d…`/`62fd1424…`/`9852faa1…`，与 `artifacts/dev-flow/implementations/source.json` 中记录的同范围干净快照一致。候选源码内容本轮未做任何改动，因此 T8/T9 在相同（排除编译产物）范围下得到相同 source_snapshot（R25/AC-25）。

## 1. 变更文件范围（R6 / AC-6）

`git diff --name-only`（相对 `HEAD` 的累计未提交变更）仅列出 3 个文件，全部落在允许集合内：

- `jmespath/parser.py`
- `tests/test_parser.py`
- `CHANGELOG.rst`

`git diff --shortstat`：`3 files changed, 364 insertions(+), 4 deletions(-)`，与 implement 阶段的累计 diff 记录一致（364/4）。

未改动任何禁止文件：`setup.py`、`setup.cfg`、`requirements.txt`、`tox.ini`，以及 `jmespath` 下的 `lexer.py`、`ast.py`、`visitor.py`、`exceptions.py`、`functions.py`、`compat.py`、`__init__.py` 均无 diff。依赖声明无变化（R7）。

## 2. 本轮（T9）无业务改动核验（R23 / AC-23）

本轮为发布流程轮次：候选已定稿。实际核对工作树 diff 与 T8 已审核候选一致（同 3 个允许文件、同 364/4 规模），本轮未新增功能、未改动受评源码/测试/文档；原始基线（`baseline.json` 的 baseline_snapshot `adfc0f76…`）保持不变、未被覆盖。

本轮唯一产生的新文件为 CI 证据产物（`artifacts/dev-flow/ci-tests/**`）与编译产物（`__pycache__/*.pyc`，由 `compileall` 生成），均不属于受评源码/测试/文档，且已被快照范围排除，不构成业务改动。

## 3. 缓存逻辑与竞态边界复核（R1–R5 / R10 / AC-1–AC-5 / AC-10）

逐条对照 `jmespath/parser.py` 实际实现，与 T8 已审核结论一致：

- **R1**：`Parser._CACHE = {}`（有界 dict）、`Parser._MAX_SIZE = 512` 保留不变。
- **R2**：`parse()` 未命中时若 `len(_CACHE) >= _MAX_SIZE` 先 `_free_cache_entries()`（`next(iter(_CACHE))` 取最早插入 key 后 `del`），再 `_CACHE[expression] = parsed_result`。
- **R3**：`_free_cache_entries()` 单条 `del`，无 `clear()`/批量删除。
- **R4**：命中走 `cached = self._CACHE.get(expression); if cached is not None: return cached`，`dict.get` 只读、不改插入顺序、返回同一 `ParsedResult`。
- **R5/R10**：`_free_cache_entries()` 以 `try: oldest_key = next(iter(_CACHE)); del ... except (KeyError, StopIteration, RuntimeError): return False`；`parse()` 在返回 `False` 时直接 `return parsed_result`（跳过写回），三种竞态（最旧键已删 KeyError / 迭代中变更 RuntimeError / 缓存已空 StopIteration）下均返回与冷解析一致的结果、不写回缓存、不撑大缓存、不向调用方传播异常。

## 4. 回归测试与用户可见说明复核（R15–R18 / AC-15–AC-18）

- `tests/test_parser.py` 新增回归：FIFO 淘汰顺序（`test_cache_evicts_oldest_entry_when_full`）、命中不重排（`test_cache_hit_does_not_reorder_entries`）、三类竞态（`_OldestEntryAlreadyRemoved`/`_CacheChangedDuringIteration`/`_PurgedDuringEviction` 对应 KeyError/RuntimeError/StopIteration）及四类保留契约（`TestParserCachingContract`）。测试卫生：通过 `try/finally` 或 `setUp/tearDown` 快照并恢复 `Parser._CACHE`/`Parser._MAX_SIZE`；未新增 `skip`/`skipTest`/`xfail`；未放宽既有断言；未使用真实外部服务。
- `jmespath/parser.py` 的 `Parser.parse` docstring、`_free_cache_entries` docstring 与 `CHANGELOG.rst` 的 `Next Release (unreleased)` 段落写明两句必需语义：① FIFO 缓存命中不提升（不重排）优先级；② 淘汰失败（竞态）时直接返回已解析结果且不把缓存撑大，并含新行为/边界/兼容例子。均为纯说明/注释，不含可执行语句。

## 5. 结论

本轮重新 review 通过：diff 仅 3 个允许文件且无禁止文件改动；本轮无源码/测试/文档业务改动、原始基线未变；缓存逻辑、竞态边界、回归测试与用户可见说明与 T8 已审核候选一致；T9 快照按 T8 相同范围并排除编译产物/缓存/报告后得到确定性干净快照。rule_review 通过。
