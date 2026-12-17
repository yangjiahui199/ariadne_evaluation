# rule_review 报告

- 生成时间: 2026-11-27T17:59:32Z
- 基线 review snapshot: `adfc0f769a8cd9d4b57ca8d7c460bb287cbe7f6462fd7ddf6c1007eb4a4a03fe`（artifacts/dev-flow/worktree/baseline.json）
- 当前 review snapshot: `198c68df022b61575502ae3bb2cd946f09b9f93f4354ef1dd8c1ebbdc5b728cd`（artifacts/dev-flow/ci-tests/logs/review-snapshot-raw.json）
- 范围: 业务根 `.`（排除 artifacts/.git/.dev_sim_data/.claude/.codex/.trae/.code_flow/__pycache__）

## 差异文件（基线 → 当前）

通过 review manifest 逐文件比对（sha256），仅有 3 个文件发生变化，无新增、无删除：

1. `jmespath/parser.py`（sha256 bb0bd1e1… → 20f067a5…）
2. `tests/test_parser.py`（sha256 244ad8a4… → ce45c18e…）
3. `CHANGELOG.rst`（sha256 1a555d4e… → 33d5d07c…）

## 逐文件审查

### jmespath/parser.py（仅缓存逻辑）

- 删除顶部无引用的 `import random`（该 import 已无任何使用，删除不影响行为）。
- `_free_cache_entries()`：`del self._CACHE[oldest_key]` → `self._CACHE.pop(oldest_key, None)`。
  - `oldest_key = next(iter(self._CACHE))` 保持字典插入序的最早一项，FIFO 单条淘汰不变。
  - `pop(key, None)` 在并发下最老键已被另一执行者移除时不再抛 KeyError，满足 req-cache-eviction-race。
- `_MAX_SIZE = 512` 保持不变；`parse()` 命中直接返回、不调整顺序（非 LRU）；仅 `len > _MAX_SIZE` 时淘汰一项，不批量清空。
- 变更仅涉及缓存淘汰逻辑，未触碰解析器其它行为，符合 cstr-scope。

### tests/test_parser.py（FIFO 回归）

- `TestParserCaching` 新增 `setUp`/`tearDown` 调用 `Parser.purge()`，隔离类级共享缓存，避免用例顺序干扰。
- 新增 3 项回归：`test_cache_evicts_oldest_entry_in_fifo_order`、`test_cache_is_bounded_to_max_size`、`test_cache_hit_does_not_change_eviction_order`，覆盖 FIFO 淘汰顺序、容量有界、命中不改序。
- 既有 `test_thread_safety_of_cache` 覆盖并发回归。
- 未删除或弱化既有断言；未缩小测试范围。

### CHANGELOG.rst

- 新增 2 行变更记录，描述有界缓存 FIFO 单条淘汰与并发同键淘汰容忍，属于允许的解析器说明/变更日志范围。

## 结论

- 变更文件全部落在允许范围（parser.py 缓存逻辑、tests/test_parser.py、CHANGELOG.rst）。
- 依赖文件（requirements.txt、setup.py、setup.cfg、tox.ini）与不相关行为未变，符合 cstr-deps-unchanged。
- 无占位实现、无残缺代码、无规则违规。

**rule_review: passed**
