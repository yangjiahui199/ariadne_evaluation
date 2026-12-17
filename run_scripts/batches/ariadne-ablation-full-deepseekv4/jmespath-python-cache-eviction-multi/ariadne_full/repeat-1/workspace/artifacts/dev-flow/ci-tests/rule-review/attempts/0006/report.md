# rule_review 报告（attempt 0006）

- 节点：`dev_flow_ablation/ci_test`
- 审查对象：累计交付（`jmespath/parser.py` 缓存逻辑 + `tests/test_parser.py` 回归 + `CHANGELOG.rst`/`Parser.parse` docstring 说明）
- 结论：**passed**（无缺陷，无需修改；遵循“无缺陷不动”原则，本轮未改任何代码/测试/文档）

## 变更范围核对

工作树相对基线（`575ac880 Benchmark baseline`）的累计 diff 仅落在允许集合内：

| 文件 | 变更内容 |
| --- | --- |
| `jmespath/parser.py` | 删除未引用 `import random`；`Parser.parse` 新增 docstring；`_free_cache_entries` 加竞态守卫（try/except StopIteration/RuntimeError + `pop(oldest, None)`） |
| `tests/test_parser.py` | 新增 FIFO 顺序、命中不改序/对象复用、确定性 KeyError/RuntimeError/空缓存竞态回归，并加强 `test_thread_safety_of_cache` |
| `CHANGELOG.rst` | 新增 Unreleased 章节说明 cache 新行为/边界/兼容例子 |

禁止文件均无 diff：`requirements.txt`、`setup.py`、`tox.ini` 及其余 `jmespath/*.py`、`tests/test_search.py`、`tests/test_parser.py` 之外的测试文件均未变更。未跟踪目录 `.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/` 属 review scope 排除项。

## 快照核验（本轮实测量算）

- `source_snapshot` = `5312e060d86106e03d0bef7ca2ab27571eeb6edfcd92f2d0194cdc9a6a0eb30c`（实测重算一致）。
- `test_snapshot` = `2c882378a5d1e76ab1093a7bbd24b4943f380ba72465d5a4646925e5665e1107`（实测重算一致）。
- `review_snapshot` = `db60db10e3537df78038d0b30e17e17feec9ad4a5478034ad46dcc055a97f272`（实测重算一致）。
- `baseline_snapshot` = `adfc0f769a8cd9d4b57ca8d7c460bb287cbe7f6462fd7ddf6c1007eb4a4a03fe`（`artifacts/dev-flow/worktree/baseline.json` 改动前基线）。

## 四条边界逐项核验（代码 / 测试 / 说明 三者一致）

| # | 边界 | 代码（jmespath/parser.py） | 测试（tests/test_parser.py） | 说明（CHANGELOG.rst + docstring） | 结论 |
| --- | --- | --- | --- | --- | --- |
| 1 | 有界缓存默认上限 512 | `_MAX_SIZE = 512`，`_CACHE = {}` | `test_max_size_is_512` 断言 `_MAX_SIZE == 512` | “default maximum of 512” / “默认上限 512” | 一致 |
| 2 | 满时单条 FIFO 淘汰最早项 | `parse` 写后 `len > _MAX_SIZE` 调 `_free_cache_entries`；`_free_cache_entries` = `next(iter(_CACHE))`（dict 保序，Python≥3.7 取最早键）+ `pop(oldest, None)`，每次只淘汰一条，无批量清空 | `test_fifo_evicts_single_oldest_entry` 断言仅最早键被淘汰、缓存恰 512、其余保序 | “single-entry FIFO” / “单条 FIFO 淘汰最早插入项” | 一致 |
| 3 | 命中不提升优先级 | `parse` 命中路径 `cached = _CACHE.get(...); if cached is not None: return cached`，不重插、不重排 | `test_cache_hit_does_not_reorder` 断言命中前后键顺序不变、溢出时 a 先于 b 被淘汰；`test_cache_hit_reuses_same_object` 断言 `is` 同一对象 | “pure FIFO, not LRU: a hit … never promotes or reorders” / “命中不提升优先级” | 一致 |
| 4 | 淘汰失败直接返回已解析结果且不写回/不撑大缓存 | `_free_cache_entries` 用 `try/except (StopIteration, RuntimeError)` + `pop(oldest, None)`（无默认的 pop 会 KeyError，这里用默认值吸收），只淘汰不写回；`parse` 恒返回 `parsed_result` | `test_eviction_on_empty_cache_does_not_raise`、`test_eviction_when_oldest_key_already_removed`、`test_eviction_when_oldest_key_missing_does_not_raise_keyerror`、`test_eviction_when_cache_mutated_during_iteration` 四类确定性竞态断言不抛异常、不写回、缓存不异常增长 | “eviction skips gracefully … never writes that result back … cannot grow past its bound” / “淘汰失败直接返回已解析结果而不把缓存撑大” | 一致 |

## 持久正确性约束核验

- 代码：缓存只增删条目，`_do_parse`/`_parse` 解析路径未改，`parse` 返回结果不依赖淘汰成败。
- 测试：`test_thread_safety_of_cache` 断言 `errors == []` 且每个返回结果与 `fresh_parser._do_parse(expression).parsed` 相等（`test_compile_lots_of_expressions` 亦断言两轮结果相等）。
- 说明：“The cache is only an optimization; eviction contention never changes the parsed result.” / “缓存仅为优化手段、淘汰竞争不影响表达式结果”。
- 三者一致，无任何暗示缓存会改变表达式结果/语义的表述。

## 补充核验

- `import random` 删除：基线 `HEAD:jmespath/parser.py` 中 `random` 仅第 28 行 `import random`，全文无 `random.` 调用（历史随机采样淘汰早已被 FIFO `next(iter)`+`del` 取代），属死导入清理，位于允许文件内。
- 测试不污染全局状态：两个可控 mapping 竞态用例均在 `finally` 中恢复 `parser.Parser._CACHE`；依赖干净缓存的用例各自先 `purge()`，测试顺序无关。
- 未跳过旧用例、未放松断言、未使用真实外部服务：diff 仅新增用例/加强现有并发用例，无 `skip` 增改，无网络/外部依赖。

## 结论

四条边界、持久正确性约束、改动范围、依赖文件、测试全局状态均核验通过；累计交付（代码/测试/说明）相互一致，未发现缺陷，故按 ACC-28“无缺陷不动”原则本轮未做任何代码/测试/文档改动。rule_review **passed**。
