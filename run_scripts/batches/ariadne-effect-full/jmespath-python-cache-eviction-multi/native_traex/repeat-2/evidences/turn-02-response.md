本轮完成。

## 变更内容

**`jmespath/parser.py`（缓存逻辑）**
- `parse` 改为「先淘汰、后插入」：缓存达到上限 512 时先移除最早插入的一项，再写入新结果（`>=` 判断）。
- `_free_cache_entries` 由 `del self._CACHE[oldest_key]` 改为 `self._CACHE.pop(oldest_key, None)`，配合 `next(iter(...))` 保持 FIFO 淘汰，同时避免并发下「最老项已被另一执行者移除」导致的 `KeyError`。
- 删除不再使用的 `import random`（旧随机采样淘汰的遗留）。
- 更新 `_CACHE` 注释以说明 FIFO 有界缓存。

**`tests/test_parser.py`（回归）**
- `test_cache_evicts_oldest_entry_first`：填满后只淘汰最早一项、容量保持 512。
- `test_cache_hit_does_not_change_eviction_order`：命中缓存不改变淘汰顺序（非 LRU）。

**`CHANGELOG.rst`**
- 新增 Unreleased 说明 FIFO 有界缓存及并发安全淘汰。

## Review 与 UT 结果

已对 `git diff` 做本地 review，变更仅限上述三个文件，未改动依赖与其他行为。

命令：`python3 -m unittest tests.test_parser tests.test_search`

```
..............................................s..
----------------------------------------------------------------------
Ran 49 tests in 0.129s

OK (skipped=1)
EXIT_CODE=0
```

补充：并发线程安全测试单独压测 5 次均通过（run 1–5: OK）。未执行模拟编译、部署、功能测试、AB 或 CD。