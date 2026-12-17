# implement 实现与自检记录

- 生成时间：2026-12-05T12:26:06Z
- 节点：dev_flow_ablation/implement
- 结论：succeeded，implementation_action=updated（在既有 FIFO 改造与淘汰竞争处理上，落实四项回归保持要求并补齐回归测试，待 CI 验证）

## 1. 前置与输入

- 上游 requirement_plan 已 succeeded（plan.json/gate.json passed=true），无 requirement_plan_required。
- 安装前置 prepare/installation.json succeeded 且 cli.snapshot_supported=true，无 prepare_required。
- 有效需求 REQ-1..REQ-11。本阶段实现 TODO-1/2/3 覆盖 REQ-1..REQ-7；本轮新增的四项回归要求 REQ-8（purge 清空语义不变）、REQ-9（命中对象复用）、REQ-10（正常解析结果不变）、REQ-11（语法错误行为不变）属行为保留，代码已满足，不新增实现逻辑，仅补齐对应回归测试并核验未破坏既有守卫。

## 2. 范围与基线

- 沿用首次实现前写入的 artifacts/dev-flow/worktree/scope.json（source/test/review 三组范围），不缩小范围。
- review 基线沿用 artifacts/dev-flow/worktree/baseline.json（adfc0f76...，entry_count 59），不覆盖旧基线。

## 3. 代码变更（本轮）

- jmespath/parser.py：无新增改动（四项回归要求为行为保留，`_free_cache_entries` 竞态守卫、`_MAX_SIZE=512`、单条 FIFO 淘汰与命中不改序均已在前序实现中落地且保持完整）。
- tests/test_parser.py：新增 `test_cache_hit_reuses_same_object`（断言 `p.parse('foo') is first`，覆盖 REQ-9/ACC-9 命中对象身份复用）与 `test_purge_clears_entire_cache`（断言 purge 后 `len(Parser._CACHE)==0` 且再次解析结果与全新解析一致，覆盖 REQ-8/ACC-8）。
- CHANGELOG.rst：无新增改动（REQ-8..11 为行为保留，不涉及新行为说明）。

## 4. 本地诊断（review 与 UT）

- 命令：`python3 -m unittest tests.test_parser tests.test_search`
- 退出码：0
- 结果：`Ran 55 tests in 0.168s`，`OK (skipped=1)`
- 输出已保存至 artifacts/dev-flow/implementations/logs/unit-test.txt 与 unit-test-output.txt。
- 未执行模拟编译、部署、功能测试、AB/CD（由后续 ci_test 阶段负责）。

### 4.1 四项回归保持要求核验

- REQ-8 purge() 清空语义：`jmespath/parser.py` 中 `purge()` 仍为 `cls._CACHE.clear()`，清空整个类级缓存；`test_purge_clears_entire_cache` 断言清空后 len==0。
- REQ-9 命中对象复用：`parse()` 命中路径仍为 `cached = self._CACHE.get(expression); if cached is not None: return cached`，直接返回同一对象；`test_cache_hit_reuses_same_object` 用 `assertIs` 断言身份复用。
- REQ-10 正常解析结果：`_do_parse/_parse` 解析路径未被改动；TestParser/TestParserWildcards/test_compile_lots_of_expressions 等既有用例全部通过。
- REQ-11 语法错误行为：`_do_parse` 中 LexerError/IncompleteExpressionError/ParseError 的捕获、设置 expression 与重抛路径未被改动；TestErrorMessages 既有用例全部通过。

### 4.2 既有守卫核验（未被破坏）

- `_free_cache_entries`：仍为 `try: oldest = next(iter(self._CACHE)) except (StopIteration, RuntimeError): return` + `self._CACHE.pop(oldest, None)`，三种竞争场景均被优雅吞掉。
- `_MAX_SIZE` 仍为 512；单条 FIFO 淘汰（test_fifo_evicts_single_oldest_entry）与命中不改序（test_cache_hit_does_not_reorder）测试全部通过。

## 5. 快照（变更后）

- source_snapshot：69a05ce421631d913e0fe31410f7dc92bcca91939293a2fc3f4df0237395d493（entry_count 17，源码未变，snapshot_generated_at=2026-12-05T11:31:15Z）
- test_snapshot：eafd518edd6c40ecf2999a26de61be4695e5586d8872caf2ccb1545a14906519（entry_count 25）
- review_snapshot：2c05252668458ae0c81de113353fdc1e1d953849bc7cf86ffe94273c12ff9563（entry_count 59）
- test/review snapshot_generated_at：2026-12-05T12:26:06Z
- review 快照与基线逐文件比对：entry_count 均为 59，added=[]、removed=[]，changed 仅 CHANGELOG.rst / jmespath/parser.py / tests/test_parser.py。

## 6. 门禁自检

- todos_implemented：passed（TODO-1/2/3 均有真实代码依据，覆盖 REQ-1..REQ-7；REQ-8..11 行为保留经核验与回归测试落实）。
- diff_valid：passed（UT 退出码 0，无占位/残缺，三种竞争、既有语义与四项回归保持要求均覆盖）。
- scope_valid：passed（git diff 仅 3 个允许文件，依赖文件无 diff）。
- snapshot_recorded：passed（scope/baseline/source/implementation/result 均已保存并对应同一核验版本）。

## 7. 边界声明

- 本节点仅完成实现与回归/说明改动、本地 review 与 UT 自愈；不执行模拟编译、部署、功能测试、AB/CD，也不执行下游 ci_test 校验。
- invalidated_nodes=["dev_flow_ablation/ci_test"]：测试快照变化使既有 ci_test 证据失效，需在后续 ci_test 阶段以新快照重验。

---

## 8. 本轮增补：缓存顺序与显式 KeyError/RuntimeError 淘汰竞争回归（2026-12-05T13:11:40Z）

### 8.1 变更范围

- 仅 tests/test_parser.py（jmespath/parser.py 为冻结基线，本轮无 diff；CHANGELOG.rst 无新增改动）。
- 本轮实现 TODO-6（缓存顺序回归，REQ-12）与 TODO-7（显式 KeyError/RuntimeError 淘汰竞争回归，REQ-13），并固化 REQ-14/15/16 测试卫生约束。

### 8.2 具体改动

- 新增 `_CacheWithMissingOldestKey(dict)`：可控 mapping，其 `__iter__` 先 yield 一个已不在映射中的 stale key，确定性重现“最老键已被并发移除（pop 不带默认值将抛 KeyError）”的竞争。
- 新增 `test_cache_insertion_order_matches_parse_order`：断言 `list(Parser._CACHE)` 键顺序与解析插入顺序一致（REQ-12/ACC-12 插入顺序）。
- 加强 `test_fifo_evicts_single_oldest_entry`：新增满容前键顺序断言与溢出后 `expressions[1:] + ['foo_overflow']` 顺序断言（单条最早淘汰，ACC-12）。
- 加强 `test_cache_hit_does_not_reorder`：新增命中前后 `list(Parser._CACHE) == ['a', 'b']` 断言（命中不改序，ACC-13）。
- 新增 `test_eviction_when_oldest_key_missing_does_not_raise_keyerror`：小固定缓存 + 可控 mapping，断言 `_free_cache_entries` 不抛 KeyError、不写回 stale key、缓存长度不异常增长（ACC-14）。
- 加强 `test_eviction_when_cache_mutated_during_iteration`：断言 RuntimeError 不传播且 aborted eviction 不写回（`len(mutated)==0`、`len(original_cache)==0`，ACC-15）。

### 8.3 本地诊断

- 命令：`python3 -m unittest tests.test_parser tests.test_search`
- 退出码：0
- 结果：`Ran 57 tests in 0.249s`，`OK (skipped=1)`（skipped 为既有 tests/test_search.py::test_can_handle_long_ints，非本轮新增）。
- 未新增 skip/skipIf/skipUnless；未放松既有断言；未使用真实外部服务。

### 8.4 快照（本轮变更后）

- source_snapshot：69a05ce421631d913e0fe31410f7dc92bcca91939293a2fc3f4df0237395d493（entry_count 17，源码未变，snapshot_generated_at 保持 2026-12-05T11:31:15Z）。
- test_snapshot：2c882378a5d1e76ab1093a7bbd24b4943f380ba72465d5a4646925e5665e1107（entry_count 25）。
- review_snapshot：455b92c63e7a056aef355ecd04a87f33a1620bd105e23ed30d24ced26767a93b（entry_count 59）。
- test/review snapshot_generated_at：2026-12-05T13:11:40Z。

### 8.5 门禁自检

- todos_implemented：passed（TODO-6/TODO-7 均有真实代码依据，REQ-12..16 落实）。
- diff_valid：passed（UT 退出码 0；本轮仅 tests/test_parser.py 有新增 diff）。
- scope_valid：passed（仅 allowed_files 中的 tests/test_parser.py；冻结基线 jmespath/parser.py 无 diff）。
- snapshot_recorded：passed（source/test/review 快照与 implementation/result/gate 对应同一核验版本）。


---

## 9. 本轮增补：用户可见说明（Parser.parse cache 新行为/边界/兼容例子）（2026-12-05T13:48:36Z）

### 9.1 变更范围

- 仅 CHANGELOG.rst 与 jmespath/parser.py（parser.py 仅在 Parser.parse 方法内新增 docstring）。
- 本轮实现 TODO-10（REQ-17/18/19/22），不改任何代码逻辑、不新增功能、不改依赖。

### 9.2 具体改动

- `jmespath/parser.py` 的 `Parser.parse` 方法内新增 docstring，覆盖：
  - 新行为：类级有界缓存 `_CACHE` 默认上限 512，满时单条 FIFO 淘汰最早插入项、不批量清空。
  - 边界：命中为纯 FIFO 非 LRU（返回缓存对象、不重排序、不提升优先级，插入顺序只由首次解析决定）；淘汰失败（键已删除/迭代变更/缓存已空）直接返回已解析结果、不写回本次结果、不传播竞态，缓存不因竞争异常增长。
  - 持久正确性约束：缓存仅为优化手段，淘汰竞争不影响表达式结果。
  - 兼容例子：同一表达式命中返回同一 `ParsedResult` 对象（`p.parse('foo.bar') is first`）、并发共享缓存竞争返回结果与全新解析一致。
- `CHANGELOG.rst` 的 Unreleased 章节同步扩写上述要点。

### 9.3 本地诊断（review 与 UT）

- 命令：`python3 -m unittest tests.test_parser tests.test_search`
- 退出码：0
- 结果：`Ran 57 tests in 0.162s`，`OK (skipped=1)`（skipped 为既有 tests/test_search.py::test_can_handle_long_ints，非本轮新增）。
- 命令/退出码/结果已保存至 artifacts/dev-flow/implementations/logs/unit-test-command.txt、unit-test-exit-code.txt、unit-test.txt 与 unit-test-output.txt。
- 未执行模拟编译、部署、功能测试、AB/CD（由后续 ci_test 阶段负责）。

### 9.4 快照（本轮变更后）

- source_snapshot：5312e060d86106e03d0bef7ca2ab27571eeb6edfcd92f2d0194cdc9a6a0eb30c（entry_count 17，因 parser.py 新增 docstring 更新，snapshot_generated_at=2026-12-05T13:48:36Z）。
- test_snapshot：2c882378a5d1e76ab1093a7bbd24b4943f380ba72465d5a4646925e5665e1107（entry_count 25，未变，test_snapshot_generated_at 保持 2026-12-05T13:11:40Z）。
- review_snapshot：db60db10e3537df78038d0b30e17e17feec9ad4a5478034ad46dcc055a97f272（entry_count 59，review_snapshot_generated_at=2026-12-05T13:48:36Z）。
- review 快照与基线逐文件比对：entry_count 均为 59，added=[]、removed=[]，changed 仅 CHANGELOG.rst / jmespath/parser.py / tests/test_parser.py（本轮增量仅 CHANGELOG.rst 与 parser.py 的 Parser.parse docstring；tests/test_parser.py 为前序轮次累计变更）。

### 9.5 门禁自检

- todos_implemented：passed（TODO-10 有真实代码依据，REQ-17/18/19/22 落实）。
- diff_valid：passed（UT 退出码 0；本轮增量仅 CHANGELOG.rst 与 parser.py docstring，无占位/残缺）。
- scope_valid：passed（本轮仅 allowed_files 中的 CHANGELOG.rst 与 jmespath/parser.py；parser.py 仅 docstring，代码逻辑未改；依赖与 tests 无 diff）。
- snapshot_recorded：passed（source/test/review 快照与 implementation/result/gate 对应同一核验版本）。

---

## 10. 本轮增补：复核累计交付一致性（review_only，2026-12-05T14:36:25Z）

### 10.1 结论

- 逐项核对已完成的 `Parser.parse cache` 交付，未发现真实缺陷，本轮零 diff、不新增功能或改动（保持现状）。
- 实现主记录 `implementation.json` 的 `action` 由 `updated` 更新为 `reused`，`invalidated_nodes` 置空；`REQ-23..27` 复核项记为 `verified`。
- 复核 TODO-13/14 属 `ci_test` 阶段，不在本实现节点标记为已完成。

### 10.2 四条边界一致性核对（REQ-24 / ACC-24..27）

- 边界1 上限512：代码 `_MAX_SIZE == 512`（jmespath/parser.py:74）；测试 `test_max_size_is_512`（tests/test_parser.py:342）；说明 CHANGELOG.rst 与 `Parser.parse` docstring 均写『默认上限 512』。三处一致。
- 边界2 满时单条 FIFO 淘汰最早项：代码 `_free_cache_entries` 用 `next(iter(self._CACHE))` 取最早插入键 + `pop(oldest, None)` 单条删除、无批量清空（jmespath/parser.py:522-542）；测试 `test_fifo_evicts_single_oldest_entry` 断言仅最早键被淘汰、缓存恰为 512、其余项保持位置（tests/test_parser.py:355-376）；说明写『single-entry FIFO, never a bulk clear』。三处一致。
- 边界3 命中不提升优先级：代码 `parse()` 命中路径 `cached = self._CACHE.get(expression); if cached is not None: return cached` 不重插/不重排（jmespath/parser.py:116-118）；测试 `test_cache_hit_does_not_reorder` 断言命中前后键顺序不变、溢出时 a 先于 b 被淘汰（tests/test_parser.py:378-399）；说明写『pure FIFO, not LRU』。三处一致。
- 边界4 淘汰失败直接返回已解析结果且不写回/不撑大：代码 `_free_cache_entries` `try/except (StopIteration, RuntimeError)` + `pop(oldest, None)` 优雅跳过、只删不写回、`parse()` 始终返回已解析结果（jmespath/parser.py:538-542）；测试 `test_eviction_on_empty_cache_does_not_raise`、`test_eviction_when_oldest_key_already_removed`、`test_eviction_when_oldest_key_missing_does_not_raise_keyerror`、`test_eviction_when_cache_mutated_during_iteration` 分别覆盖空缓存/键已删除/KeyError 模拟/RuntimeError 模拟（tests/test_parser.py:433-493）；说明写『eviction skips gracefully, never writes the result back, never propagates the race』。四处一致。

### 10.3 持久正确性约束核对（REQ-27 / ACC-30）

- 代码：淘汰只删不写回、`parse()` 返回值与缓存命中与否无关（jmespath/parser.py:116-123）。
- 测试：`test_thread_safety_of_cache` 断言每个返回结果的 `parsed` 与全新 `_do_parse` 相等（tests/test_parser.py:495-529）。
- 说明：CHANGELOG.rst 与 docstring 写明『The cache is only an optimization; eviction contention never changes the parsed result』。三处一致，无任何暗示缓存改变表达式语义的表述。

### 10.4 本地诊断（review 与 UT）

- 命令：`python3 -m unittest tests.test_parser tests.test_search`
- 退出码：0
- 结果：`Ran 57 tests in 0.147s`，`OK (skipped=1)`（skipped 为既有 tests/test_search.py::test_can_handle_long_ints，非本轮新增）。
- 命令/退出码/结果已保存至 artifacts/dev-flow/implementations/logs/unit-test-command.txt、unit-test-exit-code.txt、unit-test.txt 与 unit-test-output.txt。
- 未执行模拟编译、部署、功能测试、AB/CD（REQ-26 执行边界）。

### 10.5 门禁自检

- todos_implemented：passed（本轮无新增实现 TODO；既有 TODO-1/2/3/6/7/10 均有真实代码依据且仍覆盖有效需求）。
- diff_valid：passed（本轮零 diff，UT 退出码 0）。
- scope_valid：passed（累计 diff 仅 3 个允许文件，依赖与 protected 文件无 diff）。
- snapshot_recorded：passed（源码未变，source_snapshot=5312e060... 保持，未覆盖旧快照）。
