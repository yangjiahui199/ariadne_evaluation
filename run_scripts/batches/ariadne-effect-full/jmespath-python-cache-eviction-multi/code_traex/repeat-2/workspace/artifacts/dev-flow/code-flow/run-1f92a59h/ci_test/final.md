ci_test 阶段已完成并核验通过。

**执行内容（第 6 条：新增自动化回归）**

- 本地 review：`git diff` 仅 3 个业务文件变更（`jmespath/parser.py`、`tests/test_parser.py`、`CHANGELOG.rst`），全部在允许范围；无禁止文件、无依赖变更；review 基线 `adfc0f76…`（59 项）↔ 当前 `f5509772…`（59 项）无新增/删除文件。
- 回归齐备且确定性重现：缓存顺序（`test_cache_evicts_oldest_entry`、`test_cache_hit_does_not_change_eviction_order`、`test_cache_preserves_fifo_insertion_order`）+ 模拟 KeyError/RuntimeError（`_KeyAlreadyDeletedCache`/`_CacheAlreadyEmpty`/`_CacheMutatedDuringIteration`），经实例属性注入小固定缓存（`_make_small_cache_parser`），不改写类级 `Parser._CACHE`/`Parser._MAX_SIZE`，无 skip/放宽断言/外部服务。
- UT：`python3 -m unittest tests.test_parser tests.test_search` → exit_code=0，`Ran 55 tests ... OK (skipped=1)`。

**落盘**

- 固定结果：`artifacts/dev-flow/ci-tests/result.json` = `{"conclusion": "succeeded"}`
- 业务产物：`ci.json`、`gate.json`、`input.json`、`results.jsonl` 已更新；新增 `rule-review/attempts/0006/`、`unit-test/attempts/0005/` 证据目录。

完成。