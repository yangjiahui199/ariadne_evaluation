# rule_review 报告（attempt 0003）

- 生成时间: 2026-11-27T18:31:02Z
- 基线 review snapshot: `adfc0f769a8cd9d4b57ca8d7c460bb287cbe7f6462fd7ddf6c1007eb4a4a03fe`（artifacts/dev-flow/worktree/baseline.json）
- 当前 review snapshot: `50a522ace7f82eb0124215555ca56ca8599fc7aa6f1ed4ff780b2b88d93cbed9`（artifacts/dev-flow/ci-tests/logs/review-snapshot-raw-0003.json）
- 范围: 业务根 `.`（排除 artifacts/.git/.dev_sim_data/.claude/.codex/.trae/.code_flow/jmespath/__pycache__/tests/__pycache__）

## 差异文件（基线 → 当前）

通过 review manifest 逐文件比对（sha256），仅有 3 个文件发生变化，无新增、无删除（entry_count 59 → 59）：

1. `jmespath/parser.py`（sha256 bb0bd1e1… → cd188bed…）
2. `tests/test_parser.py`（sha256 244ad8a4… → dd42a55b…）
3. `CHANGELOG.rst`（sha256 1a555d4e… → fcef3dfd…）

## 逐文件审查

### jmespath/parser.py（仅缓存逻辑）

- 删除顶部无引用的 `import random`（无任何使用点，删除不影响行为）。
- `parse()`：改为「先淘汰后写入」。缓存命中直接返回同一缓存对象；未命中解析成功后，若 `len(_CACHE) >= _MAX_SIZE` 先调用 `_free_cache_entries()`；当该调用返回 False（发生竞态）时，直接 `return parsed_result`，不把本次结果写入缓存、不向调用方抛异常。否则再 `self._CACHE[expression] = parsed_result`。
- `_free_cache_entries()`：
  - `try: oldest_key = next(iter(self._CACHE))` 捕获 `StopIteration`（缓存已空）与 `RuntimeError`（迭代期间变更），返回 False。
  - `self._CACHE.pop(oldest_key, None) is None` 表示最老键已被另一执行者删除，返回 False。
  - 正常淘汰一项返回 True。
- `_MAX_SIZE = 512` 保持不变；命中直接返回不调整顺序（非 LRU）；每次超限仅淘汰最早插入一项，无批量清空。
- `Parser.purge()` 仍为类方法（`cls._CACHE.clear()`），未改动，保持清空并可重新累积的契约。
- 解析器其它行为（`_do_parse` 错误包装、`_parse` AST 构建、`ParsedResult.search`）均未触碰；缓存命中返回同一对象、正常表达式结果与语法/词法/未完成表达式错误契约保持不变。
- 变更仅涉及缓存淘汰逻辑，符合 cstr-scope；依赖文件未变，符合 cstr-deps-unchanged。

### tests/test_parser.py（竞态 + FIFO + 保持性回归）

- `TestParserCaching` 新增 `setUp`/`tearDown` 调用 `Parser.purge()`，隔离类级共享缓存。
- 新增竞态回归：`test_free_cache_entries_tolerates_empty_cache`（空缓存）、`test_free_cache_entries_tolerates_already_deleted_key`（键已删除）、`test_free_cache_entries_tolerates_iteration_change`（迭代变更）、`test_race_during_eviction_returns_result_without_caching`（竞态时返回结果且不写回缓存）。
- 保留 FIFO 回归：`test_cache_evicts_oldest_entry_in_fifo_order`、`test_cache_is_bounded_to_max_size`、`test_cache_hit_does_not_change_eviction_order`。
- 新增保持性回归：`test_cache_hit_returns_same_object`（`assertIs` 命中返回同一对象）、`test_normal_expression_results_preserved_across_cache`（顶层 search 结果一致）、`test_syntax_error_preserved_with_cache`（ParseError 类型与消息不变），并强化 `test_cache_purge`（purge 后 `_CACHE` 不含表达式、重新解析后重新累积）。
- 既有 `test_thread_safety_of_cache` 覆盖并发回归；`TestErrorMessages` 系列用例仍覆盖语法/词法/未完成表达式错误契约。
- 未删除或弱化既有断言；未缩小测试范围。

### CHANGELOG.rst

- 新增变更记录，描述有界缓存 FIFO 单条淘汰与并发淘汰竞态容忍（键已删除/迭代变更/缓存已空时返回解析结果且不重写缓存），属于允许的解析器说明/变更日志范围。

## 结论

- 变更文件全部落在允许范围（parser.py 缓存逻辑、tests/test_parser.py、CHANGELOG.rst）。
- 依赖文件（requirements.txt、setup.py、setup.cfg、tox.ini）与不相关行为未变，符合 cstr-deps-unchanged。
- `Parser.purge()`、命中对象复用、正常表达式结果与语法错误契约均保留，并由新增/强化回归覆盖。
- 无占位实现、无残缺代码、无规则违规。

**rule_review: passed**
