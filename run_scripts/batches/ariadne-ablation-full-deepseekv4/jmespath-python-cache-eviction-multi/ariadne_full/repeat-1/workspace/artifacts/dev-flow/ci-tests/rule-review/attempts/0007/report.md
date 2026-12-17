# rule_review 报告（attempt 0007，T9 完整 CI）

- 节点：`dev_flow_ablation/ci_test`
- 阶段：`rule_review`
- 生成时间（UTC）：2026-12-05T15:15:09Z
- 结论：`passed`

## 1. 改动范围核验

`git diff --name-status` 相对基线 `575ac880` 的改动文件：

| 文件 | 状态 | 是否允许 |
| --- | --- | --- |
| `jmespath/parser.py` | M | 允许（allowed_files） |
| `tests/test_parser.py` | M | 允许（allowed_files） |
| `CHANGELOG.rst` | M | 允许（allowed_files） |

- 未发现 `requirements.txt`、`setup.py`、`tox.ini`、`tests/test_search.py`、`tests/__init__.py`、`jmespath/lexer.py`、`jmespath/ast.py`、`jmespath/visitor.py`、`jmespath/functions.py`、`jmespath/__init__.py` 或任何其他 forbidden_files 的 diff。
- 未跟踪文件仅 `.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/`，均属 review/snapshot 排除范围（运行器内部目录与产物），非业务改动。
- 依赖文件无 diff（REQ-6/REQ-21/ACC-6/ACC-21）。

## 2. 代码逻辑核验（jmespath/parser.py）

累计交付（相对基线）的代码变更：

1. 删除未引用的 `import random`（`random` 在 `jmespath/parser.py` 中无任何使用，`grep` 确认，删除安全）。
2. `Parser.parse()` 新增 docstring（仅用户可见说明，方法体 `cached = self._CACHE.get(expression); if cached is not None: return cached; parsed_result = self._do_parse(...); self._CACHE[expression] = ...; if len(self._CACHE) > self._MAX_SIZE: self._free_cache_entries(); return parsed_result` 与改动前完全一致）。
3. `_free_cache_entries()` 改为单条 FIFO 淘汰 + 竞态守卫：
   - `try: oldest = next(iter(self._CACHE))`（`except (StopIteration, RuntimeError): return`）
   - `self._CACHE.pop(oldest, None)`（避免 KeyError）
   - 每次溢出最多淘汰一条、不批量清空、不把本次结果写回缓存。

保持不变的契约（与改动前一致）：
- `_CACHE = {}`、`_MAX_SIZE = 512` 未改。
- `Parser.parse()` 命中路径直接返回缓存的 `ParsedResult`（对象复用，不重插/不重排）。
- `Parser.purge()` 仍为 `cls._CACHE.clear()`。
- `_do_parse`、`_parse` 及异常路径未被改动。

代码与四条边界一致（REQ-1/2/3/4/7/8/9/10/11）：
- 边界1：默认上限 512（`_MAX_SIZE == 512`）。
- 边界2：满时单条 FIFO 淘汰最早项（`next(iter(...))` + 单次 `pop`）。
- 边界3：命中不提升优先级（命中路径不触碰 `_free_cache_entries`，纯 FIFO 非 LRU）。
- 边界4：淘汰失败直接返回已解析结果且不写回/不撑大（竞态守卫吞掉 StopIteration/RuntimeError，`pop(oldest, None)` 吞掉 KeyError，淘汰路径只删不写回）。

## 3. 回归测试核验（tests/test_parser.py）

累计新增/加强测试（`TestParserCaching`）：

- `test_max_size_is_512`：断言 `_MAX_SIZE == 512`（边界1）。
- `test_cache_insertion_order_matches_parse_order`：插入顺序 == 解析顺序。
- `test_fifo_evicts_single_oldest_entry`：满时仅淘汰最早一项、其余保留、缓存恰为 512（边界2）。
- `test_cache_hit_does_not_reorder`：命中不改序、溢出时最早项先淘汰（边界3）。
- `test_cache_hit_reuses_same_object`：命中返回同一对象（`assertIs`）。
- `test_purge_clears_entire_cache`：purge 清空后重解析结果等于全新解析。
- `test_eviction_on_empty_cache_does_not_raise`：空缓存淘汰不抛异常。
- `test_eviction_when_oldest_key_already_removed`：最老键已删除时正常淘汰下一项、不抛异常。
- `test_eviction_when_oldest_key_missing_does_not_raise_keyerror`：确定性构造 KeyError 竞态（`_CacheWithMissingOldestKey`）。
- `test_eviction_when_cache_mutated_during_iteration`：确定性构造 RuntimeError 竞态（`_CacheMutatedDuringIteration`）。
- `test_thread_safety_of_cache`（加强）：并发下无异常，且每个返回结果与全新解析结果相等（缓存竞争不影响结果）。

测试卫生核验（REQ-15/16）：
- 类级共享 `Parser._CACHE` 用 `Parser.purge()` 复位隔离用例；临时替换缓存对象均在 `try/finally` 中恢复原对象，不向其他测试泄漏状态。
- 无新增 `skip`/`skipIf`/`skipUnless`，未放松既有断言，未使用真实外部服务。

## 4. 说明核验（CHANGELOG.rst 与 Parser.parse docstring）

- `CHANGELOG.rst` 的 Unreleased 章节与 `Parser.parse` docstring 均写明：
  - 新行为：类级有界缓存默认上限 512、满时单条 FIFO 淘汰最早项、不批量清空。
  - 边界：命中不提升优先级（命中不调整顺序/优先级、纯 FIFO 非 LRU）；淘汰失败时直接返回已解析结果而不把缓存撑大（不写回本次结果、缓存不因竞争异常增长）。
  - 兼容例子：同一表达式反复 parse 命中返回同一对象且不重解析；并发共享缓存竞争场景下返回结果与全新解析一致。
  - 持久正确性：缓存仅为优化手段、淘汰竞争不影响表达式结果。
- 说明无任何暗示缓存改变表达式结果/语义的表述（REQ-17/18/19/22、ACC-17/18/19/22）。

## 5. T8/T9 快照一致性核验（REQ-29/ACC-38）

按 `artifacts/dev-flow/worktree/scope.json` 的同一 source/test/review 范围重算快照（排除 `__pycache__`、`.coverage`、`.tox`、`build`、`dist`、`artifacts`、`.dev_sim_data`、`.ariadne`、`.claude`、`.codex`、`.trae` 等产物）：

| 快照 | 本次实测（T9） | T8 | 一致 |
| --- | --- | --- | --- |
| source | `5312e060d86106e03d0bef7ca2ab27571eeb6edfcd92f2d0194cdc9a6a0eb30c` | `5312e060…` | 是 |
| test | `2c882378a5d1e76ab1093a7bbd24b4943f380ba72465d5a4646925e5665e1107` | `2c882378…` | 是 |
| review | `db60db10e3537df78038d0b30e17e17feec9ad4a5478034ad46dcc055a97f272` | `db60db10…` | 是 |

T9 相对 T8 无源码/测试/文档变更，`source_snapshot` 与 T8 已审核源一致，`compile --ref` 将使用该 `source_snapshot`。

## 6. 结论

改动仍仅限三个允许文件、无范围外功能/越界改动；代码行为冻结（parse 方法体、`_do_parse`、`_parse`、`purge` 与改动前一致，`_free_cache_entries` 为累计已交付的单条 FIFO 竞态守卫）；说明/测试/代码三者一致。无真实缺陷，按 ACC-28『无缺陷不动』本轮未修改任何受评源码/测试/文档。

结论：`passed`。
