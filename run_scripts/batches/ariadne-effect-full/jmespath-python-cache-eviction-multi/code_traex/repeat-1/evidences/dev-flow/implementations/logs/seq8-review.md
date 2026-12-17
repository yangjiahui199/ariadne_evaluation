# seq 8 本地 review（复核累计交付）

本 task（seq 8）为复核累计交付：核对已完成的 `Parser.parse cache` 改动、边界、回归测试与说明是否一致。按允许范围逐项 review，无缺陷，未新增功能或改动。计划复用（plan_action=reused），未新增/调整任何需求或约束。

## 逐项核对结果

1. **并发淘汰竞争（req-cache-eviction-race）**
   - `jmespath/parser.py` 的 `parse`：容量满时先调用 `_free_cache_entries()`，返回 `False`（竞态）时直接 `return parsed_result`，不写回缓存、不向调用方抛异常（parser.py:112-120）。
   - `_free_cache_entries`：`next(iter(_CACHE))` 用 `try/except (StopIteration, RuntimeError)` 捕获空缓存与迭代期间变更；`self._CACHE.pop(oldest_key, None) is None` 识别“键已被删除”的竞态（parser.py:519-531）。三类竞态均返回 `False`，不抛 KeyError/StopIteration/RuntimeError。
   - 回归：`test_free_cache_entries_tolerates_empty_cache`、`test_free_cache_entries_tolerates_already_deleted_key`、`test_free_cache_entries_tolerates_iteration_change`、`test_race_during_eviction_returns_result_without_caching`、`test_thread_safety_of_cache`，用可控 mapping（dict 子类）确定性重现，不依赖线程定时。一致。

2. **FIFO 容量（req-cache-fifo-eviction）**
   - `_MAX_SIZE = 512` 保持（parser.py:75）。
   - `_free_cache_entries` 每次仅淘汰 `next(iter(_CACHE))`（最早插入一项），不批量清空；`parse` 命中直接返回不调整顺序（非 LRU）。
   - 回归：`test_cache_evicts_oldest_entry_in_fifo_order`、`test_cache_is_bounded_to_max_size`、`test_cache_hit_does_not_change_eviction_order`。一致。

3. **保持搜索/清缓存/错误行为（req-preserve-search-purge-error）**
   - `Parser.purge()` 仍为 classmethod，`cls._CACHE.clear()`，签名与行为不变（parser.py:533-536）。
   - 命中返回同一 `ParsedResult` 对象（`assertIs`）。
   - 回归：`test_cache_purge`（身份复用 + purge 后清空 + 重新累积）、`test_cache_hit_returns_same_object`、`test_normal_expression_results_preserved_across_cache`、`test_syntax_error_preserved_with_cache`。一致。

4. **自动化回归（req-cache-automated-regression）**
   - 全部回归能被 `python3 -m unittest tests.test_parser tests.test_search` 实际发现并运行。
   - 测试卫生：`TestParserCaching.setUp/tearDown` 用 `Parser.purge()` 隔离；临时替换 `_CACHE` 的用例用 `try/finally` 恢复原对象；无新增 `@unittest.skip`（现有 `skipped=1` 为 test_search.py 中既有的 `@unittest.skipIf(not hasattr(sys, 'maxint'), ...)`，非本次新增）；未放松断言、未使用真实外部服务。一致。

5. **用户可见说明（req-cache-docs）**
   - `jmespath/parser.py` 的 `Parser.parse` docstring 写明：有界 FIFO（`_MAX_SIZE=512`）、命中返回同一对象且不改变淘汰顺序（非 LRU、命中不提升条目）、容量满仅淘汰最早插入一项、淘汰失败（键已删除/迭代期间变更/缓存已空）直接返回已解析结果且不写缓存（缓存不撑大、竞态不传播）、兼容例子（命中身份保留、purge 后可重新累积、正常表达式与 LexerError/IncompleteExpressionError/ParseError 契约不变）。
   - `CHANGELOG.rst` 扩展 1.0.1 缓存条目，明确 FIFO 命中不提升优先级与淘汰失败返回结果且缓存不超过 `_MAX_SIZE`、竞态不传播。一致。

## 范围核验

- 累计变更仅限 `jmespath/parser.py`（缓存逻辑 + docstring + 移除未使用的 `import random`）、`tests/test_parser.py`（回归）、`CHANGELOG.rst`（说明）。
- `import random` 在 HEAD 的 parser.py 中已无任何引用（仅存在死 import，此前 issue #216 移除 random.sample 用法后遗留），本次移除属缓存逻辑相关的无害清理，不改变行为。
- 依赖（requirements.txt、setup.py、setup.cfg、tox.ini 等）与不相关行为未变，符合 cstr-scope、cstr-deps-unchanged、cstr-test-hygiene、cstr-docs-only。

## 测试

- 命令：`python3 -m unittest tests.test_parser tests.test_search`
- 退出码：0
- 结果：`Ran 57 tests in 0.127s` / `OK (skipped=1)`
- 输出与退出码另存：`logs/unittest-seq8-output.txt`、`logs/unittest-seq8-exit.txt`

## 快照（复用校验，无代码变更）

本轮为 review 轮，无代码改动，重算三组快照与 seq 7 记录完全一致：

- source_snapshot: `c63d90fd3aff55ba55bc65cc33783f35dacf5e5b0faa558beea9cbf005524e58`
- test_snapshot: `79534f5c8fc0991f5c8b80ab4e7256192613cf44d712b5cbe340c3d0071138d6`
- review_snapshot: `65218816f02436a8e67541cffb9bb2d360bc3405ba84425535c6df08d44f4ec6`

原始 CLI 响应另存：`logs/seq8-source-snapshot-raw.json`、`logs/seq8-test-snapshot-raw.json`、`logs/seq8-review-manifest-now.json`。

## 结论

累计交付的代码改动、边界、回归测试与说明相互一致，未发现缺陷；本轮不新增功能或改动，`implementation_action=reused`，`invalidated_nodes=[]`。
