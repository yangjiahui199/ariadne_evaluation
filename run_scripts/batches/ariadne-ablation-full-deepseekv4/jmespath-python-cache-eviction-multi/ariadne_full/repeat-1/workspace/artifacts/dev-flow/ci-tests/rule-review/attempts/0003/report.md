# rule_review 报告（attempt 0003）

- 节点：`dev_flow_ablation/ci_test`
- 审查对象：本轮实际变更 = `tests/test_parser.py` 新增两个回归测试（`test_cache_hit_reuses_same_object`、`test_purge_clears_entire_cache`），`jmespath/parser.py` 本轮未改动
- 结论：**passed**（无违规、无需修改）

## 变更范围核对

本轮（相对上一轮 CI attempt 0002）的增量变更仅落在 `tests/test_parser.py`：

- 新增 `test_cache_hit_reuses_same_object`（`tests/test_parser.py:364-370`）：`assertIs(p.parse('foo'), first)`，验证命中复用同一 `ParsedResult` 对象。
- 新增 `test_purge_clears_entire_cache`（`tests/test_parser.py:383-394`）：解析两条后 `purge()` 使 `len(Parser._CACHE) == 0`，再次解析结果与全新解析一致。

`jmespath/parser.py` 与 `CHANGELOG.rst` 本轮无 diff。实现记录 `artifacts/dev-flow/implementations/changes.jsonl` 第三条（`generated_at 2026-12-05T12:26:06Z`）同样只列 `tests/test_parser.py`，与本次快照一致。

工作树相对基线的累计 diff 仍仅落在允许集合 `CHANGELOG.rst`、`jmespath/parser.py`、`tests/test_parser.py` 内；禁止文件（`requirements.txt`、`setup.py`、`tox.ini`、其他 `jmespath/*.py`、其他 `tests/*`）均无 diff，`tests/test_search.py` 无 diff。未跟踪目录 `.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/` 属 review scope 排除项。

## 快照核验

- `source_snapshot` = `69a05ce421631d913e0fe31410f7dc92bcca91939293a2fc3f4df0237395d493`（本轮与上一轮实现记录完全一致，证明 `jmespath/parser.py` 本轮未改动）。
- `review_snapshot` = `2c05252668458ae0c81de113353fdc1e1d953849bc7cf86ffe94273c12ff9563`。
- `baseline_snapshot` = `adfc0f769a8cd9d4b57ca8d7c460bb287cbe7f6462fd7ddf6c1007eb4a4a03fe`（`artifacts/dev-flow/worktree/baseline.json` 中改动前基线）。

## 重点核验（本轮专项，对应任务列的七项不变量）

| 核验点 | 结果 | 依据 |
| --- | --- | --- |
| `Parser.purge()` 仍清空缓存 | 通过 | `jmespath/parser.py:511-514` 仍为类方法 `cls._CACHE.clear()`，未因缓存改造被改变/绕过；`test_purge_clears_entire_cache` 断言清空后 `len==0` |
| 缓存命中路径仍复用同一 `ParsedResult` 对象 | 通过 | `jmespath/parser.py:83-85` `cached = self._CACHE.get(...); if cached is not None: return cached` 直接返回同一对象，不复制/不重解析/不重建；`test_cache_hit_reuses_same_object` 用 `assertIs` 验证身份复用 |
| 正常表达式结果不变 | 通过 | `_do_parse`/`_parse`（`jmespath/parser.py:92-114`）及所有 AST 构造路径未改动；`TestParser`/`TestParserWildcards`/`test_compile_lots_of_expressions` 等既有用例全部通过 |
| 语法错误报告/抛出行为不变 | 通过 | `_do_parse`（`jmespath/parser.py:92-103`）对 `LexerError`/`IncompleteExpressionError`/`ParseError` 的 `set_expression`/`expression` 赋值与 re-raise 路径未改动；`_error_nud_token`/`_raise_parse_error_for_token`/`_raise_parse_error_maybe_eof` 未改动；`TestErrorMessages` 全部通过 |
| `_free_cache_entries` 竞态守卫未被破坏 | 通过 | `jmespath/parser.py:489-509` 仍为 `try/except (StopIteration, RuntimeError)` 包裹 `next(iter(self._CACHE))` + `self._CACHE.pop(oldest, None)` |
| `_MAX_SIZE = 512` 未被破坏 | 通过 | `jmespath/parser.py:74` 仍为 `_MAX_SIZE = 512`；`test_max_size_is_512` 断言 |
| 单条 FIFO 淘汰与命中不改序未被破坏 | 通过 | `jmespath/parser.py:82-90` 仅在 `len(_CACHE) > _MAX_SIZE` 时调用 `_free_cache_entries`，每次仅 `pop` 最早插入键（dict 保序），不批量清空；命中路径提前 `return` 不重插；`test_fifo_evicts_single_oldest_entry`/`test_cache_hit_does_not_reorder` 覆盖 |

## 测试侧核对（`tests/test_parser.py`）

- 本轮新增的 `test_cache_hit_reuses_same_object`、`test_purge_clears_entire_cache` 与既有 `test_max_size_is_512`、`test_fifo_evicts_single_oldest_entry`、`test_cache_hit_does_not_reorder`、`test_eviction_on_empty_cache_does_not_raise`、`test_eviction_when_oldest_key_already_removed`、`test_eviction_when_cache_mutated_during_iteration`、`test_thread_safety_of_cache`、`test_compile_lots_of_expressions`、`test_cache_purge`、`TestErrorMessages` 等共同覆盖七项不变量。

## 结论

全部核验点通过，本轮仅新增两个回归测试，`jmespath/parser.py` 未改动，七项不变量均保持。无范围外改动、无依赖变更、无行为回归。rule_review **passed**。
