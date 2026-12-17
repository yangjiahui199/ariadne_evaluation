# rule_review 报告（attempt 0004）

- 节点：`dev_flow_ablation/ci_test`
- 审查对象：本轮实际变更 = `tests/test_parser.py` 增补缓存顺序与显式 KeyError/RuntimeError 淘汰竞争回归；`jmespath/parser.py` 冻结基线本轮未改动
- 结论：**passed**（无违规、无需修改）

## 变更范围核对

本轮（相对上一轮 CI attempt 0003）的增量变更仅落在 `tests/test_parser.py`：

- 实现记录 `artifacts/dev-flow/implementations/changes.jsonl` 第 4 条（`generated_at 2026-12-05T13:11:40Z`）`files` 仅含 `["tests/test_parser.py"]`，summary 明确 “jmespath/parser.py 冻结基线未改动”。
- 新增 `test_cache_insertion_order_matches_parse_order`：断言 `list(Parser._CACHE)` 键顺序与解析插入顺序一致。
- 新增可控 mapping `_CacheWithMissingOldestKey` 与 `test_eviction_when_oldest_key_missing_does_not_raise_keyerror`：用小固定缓存确定性重现 KeyError 淘汰竞争（`pop(oldest, None)` 不抛、不写回、长度不异常增长）。
- 加强 `test_fifo_evicts_single_oldest_entry`（满容前键顺序、溢出后仅最早键被淘汰且其余 512 项保持位置）与 `test_cache_hit_does_not_reorder`（命中前后键顺序不变、溢出时最早插入键先被淘汰）的顺序断言。
- 加强 `test_eviction_when_cache_mutated_during_iteration`：断言 `__iter__` 抛 RuntimeError 时 `_free_cache_entries` 不传播且不写回。

`jmespath/parser.py` 与 `CHANGELOG.rst` 本轮无 diff。工作树相对基线的累计 diff 仍仅落在允许集合 `CHANGELOG.rst`、`jmespath/parser.py`、`tests/test_parser.py` 内；禁止文件（`requirements.txt`、`setup.py`、`tox.ini`、其他 `jmespath/*.py`、其他 `tests/*`）均无 diff，`tests/test_search.py` 无 diff。未跟踪目录 `.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/` 属 review scope 排除项。

## 快照核验（本轮实测量算）

- `source_snapshot` = `69a05ce421631d913e0fe31410f7dc92bcca91939293a2fc3f4df0237395d493`（实测重算与实现记录冻结值完全一致，证明 `jmespath/parser.py` 本轮未改动）。
- `test_snapshot` = `2c882378a5d1e76ab1093a7bbd24b4943f380ba72465d5a4646925e5665e1107`（本轮测试增量状态）。
- `review_snapshot` = `455b92c63e7a056aef355ecd04a87f33a1620bd105e23ed30d24ced26767a93b`（实测重算与冻结值一致）。
- `baseline_snapshot` = `adfc0f769a8cd9d4b57ca8d7c460bb287cbe7f6462fd7ddf6c1007eb4a4a03fe`（`artifacts/dev-flow/worktree/baseline.json` 中改动前基线）。

## 重点核验（本轮任务专项）

| 核验点 | 结果 | 依据 |
| --- | --- | --- |
| 改动范围仅 `tests/test_parser.py`（必要时 CHANGELOG.rst） | 通过 | changes.jsonl 第 4 条 `files=["tests/test_parser.py"]`；本轮 CHANGELOG.rst 无 diff |
| `jmespath/parser.py` 冻结基线未改 | 通过 | `source_snapshot` 实测重算 = `69a05ce…`，与冻结基线一致；`_free_cache_entries` 竞态守卫 / `_MAX_SIZE=512` / 单条 FIFO 淘汰 / 命中不改序均保持 |
| 新增回归覆盖缓存顺序 | 通过 | `test_cache_insertion_order_matches_parse_order`（新增）、`test_fifo_evicts_single_oldest_entry`（加强顺序断言）、`test_cache_hit_does_not_reorder`（加强顺序断言） |
| 显式模拟 KeyError/RuntimeError 淘汰竞争 | 通过 | `_CacheWithMissingOldestKey` + `test_eviction_when_oldest_key_missing_does_not_raise_keyerror`（确定性 KeyError 竞争）；`_CacheMutatedDuringIteration` + `test_eviction_when_cache_mutated_during_iteration`（RuntimeError 不传播、不写回） |
| 未改写测试全局状态 | 通过 | 临时替换 `Parser._CACHE` 的两个用例均 `try/finally` 恢复 `original_cache`；其余用例以 `p.purge()` 复位隔离，不向其他测试泄漏共享状态 |
| 未跳过旧用例 | 通过 | `grep` 无 `skip/skipIf/skipUnless/expectedFailure`；`Ran 57 tests` 中仅 1 个原有 skip，非新增 |
| 未放松断言 | 通过 | 本轮只新增/加强断言，未删除或弱化任何既有断言；`test_compile_lots_of_expressions` 仅更新注释 |
| 未使用真实外部服务 | 通过 | 新增用例仅用本地 dict/可控 mapping/threading，无网络、socket、subprocess、mock.patch 等 |

## 结论

全部核验点通过：本轮仅 `tests/test_parser.py` 增补缓存顺序与显式 KeyError/RuntimeError 淘汰竞争回归，`jmespath/parser.py` 冻结基线未改，无范围外改动、无全局状态泄漏、无跳过/放松断言、无外部服务。rule_review **passed**。
