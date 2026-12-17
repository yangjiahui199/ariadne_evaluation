完成。

implement 阶段已执行完毕并核验通过：

- **前置**：prepare（`cli.snapshot_supported=true`）与 requirement-plans（gate passed，`ab_required=false`、`cd_required=false`）均满足。
- **实现**：针对第 4 条契约保持需求 `req-preserve-cache-contracts` 增量补齐——
  - `tests/test_parser.py`：新增 `test_cache_purge_clears_entire_cache`（purge 显式清空整个缓存 + `is` 恒等命中）和 `test_cache_hit_returns_same_object`（命中返回同一对象）。
  - `CHANGELOG.rst`：新增条目记录 `Parser.purge()`、命中对象复用、正常表达式结果与语法错误契约保持。
  - `jmespath/parser.py` 本轮无需改动（purge 与对象复用契约已保持）。
- **验证**：`python3 -m unittest tests.test_parser tests.test_search` 退出码 0，`Ran 54 tests ... OK (skipped=1)`。
- **门禁**：四项实现门禁（todos_implemented / diff_valid / scope_valid / snapshot_recorded）全部 passed；快照已重算并保存。
- **固定结果**：已写入 `artifacts/dev-flow/implementations/result.json` → `{"conclusion": "succeeded"}`。