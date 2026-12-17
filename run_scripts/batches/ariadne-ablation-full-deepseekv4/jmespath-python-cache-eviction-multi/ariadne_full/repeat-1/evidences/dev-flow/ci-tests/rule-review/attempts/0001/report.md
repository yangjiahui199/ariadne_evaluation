# rule_review 报告（attempt 0001）

- 节点：`dev_flow_ablation/ci_test`
- 计划：`artifacts/dev-flow/requirement-plans/plan.json`
- 实现：`artifacts/dev-flow/implementations/implementation.json`
- 审查方式：对工作树实际 `git diff` 逐文件、逐项核对计划验收点（REQ-1~6 / ACC-1~6）。
- 结论：**passed**（无违规，无需修改）。

## 变更范围核对（REQ-5 / ACC-5）

`git diff --name-only` 实际改动文件仅 3 个，全部落在允许集合内：

- `CHANGELOG.rst`
- `jmespath/parser.py`
- `tests/test_parser.py`

禁止文件（`requirements.txt`、`setup.py`、`tox.ini`、其他 `jmespath/*.py`、其他 `tests/*`）均无 diff。
工作树中的未跟踪目录（`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/`）属于 review scope 排除项，非业务变更。

## 逐项验收

| 验收点 | 结果 | 依据 |
| --- | --- | --- |
| REQ-1/ACC-1 缓存有界、上限 512 不变 | passed | `jmespath/parser.py:73-74` 保留 `_CACHE = {}` 与 `_MAX_SIZE = 512`，diff 未改上限；`tests/test_parser.py` 新增 `test_max_size_is_512` 断言 `== 512`。 |
| REQ-2/ACC-2 容量满单条 FIFO 淘汰、不批量清空 | passed | `_free_cache_entries`（`jmespath/parser.py:489-498`）改为 `self._CACHE.pop(next(iter(self._CACHE)), None)`：`next(iter(...))` 取最早插入项，`pop` 一次只删一条；`parse()` 先写入新结果再在超限时调用（`jmespath/parser.py:86-89`），每次仅淘汰一条。新增 `test_fifo_evicts_single_oldest_entry` 验证溢出后仅最早键被淘汰、缓存大小恰为 512。 |
| REQ-3/ACC-3 命中不改插入顺序 | passed | `parse()` 命中路径 `cached = self._CACHE.get(...); if cached is not None: return cached`（`jmespath/parser.py:83-85`）直接返回、不重插；`_free_cache_entries` 仅由未命中写入后的超限分支触发，命中不触碰。新增 `test_cache_hit_does_not_reorder` 验证 a 命中后仍先于 b 被淘汰。 |
| REQ-4/ACC-4 淘汰竞争不影响结果 | passed | `pop(..., None)` 带默认值，条目已被另一执行者移除时不再抛 `KeyError`；加强后的 `test_thread_safety_of_cache` 断言无异常且每个返回结果 `parsed.parsed == fresh_parser._do_parse(expression).parsed`。 |
| REQ-5/ACC-5 改动仅限允许文件 | passed | 见上文范围核对。 |
| REQ-6/ACC-6 依赖与不相关行为不变 | passed | `requirements.txt`/`setup.py`/`tox.ini` 无 diff；`import random` 删除前已确认 `parser.py` 内无任何 `random.` 引用（基线仅有无用导入，删除无行为影响）；`tests/test_parser.py` 自含 `import random/string/threading`，仍使用；`tests/test_search.py` 未改动且随 UT 通过。 |

## 缓存淘汰竞争不影响表达式结果（专项）

- 旧实现 `oldest_key = next(iter(self._CACHE)); del self._CACHE[oldest_key]` 为“读键+删除”两步非原子操作，并发下最老条目被移除后会抛 `KeyError`。
- 新实现 `self._CACHE.pop(next(iter(self._CACHE)), None)` 是单步带默认值的删除，最坏情况只是本轮不淘汰（缓存大小短暂超限一项），但缓存仅是优化，返回的 `ParsedResult` 来自 `_do_parse` 全新解析，与缓存状态无关；并发回归测试逐项断言结果等于全新解析，验证淘汰竞争不改变表达式结果。

## 审查结论

全部 6 项验收通过，实际改动与计划 TODO-1/2/3 一一对应，无范围外改动、无依赖变更、无行为回归。rule_review **passed**。
