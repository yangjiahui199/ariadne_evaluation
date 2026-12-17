本轮完成。

## 变更内容

**`jmespath/parser.py`（缓存逻辑）**
- `_free_cache_entries` 改为返回布尔值，并包裹 `next(iter(self._CACHE))`：
  - `StopIteration`（缓存已空）→ 返回 `False`；
  - `RuntimeError`（迭代期间字典被并发修改）→ 返回 `False`；
  - 淘汰的键已被并发移除时 `pop(key, None)` 返回 `None` → 返回 `False`。
- `parse` 在淘汰失败（返回 `False`）时，直接返回已解析结果，**不写入缓存**、不把竞态异常抛给调用方。

**`tests/test_parser.py`（回归）**
- `test_free_cache_entries_handles_empty_cache`：空缓存时淘汰助手返回 `False` 而非抛异常。
- `test_parse_skips_cache_write_when_eviction_races`：淘汰失败时 `parse` 仍返回正确结果，且不把该结果写入缓存。

**`CHANGELOG.rst`**
- 补充淘汰竞态处理说明（键已删除、迭代变更、缓存已空时仍返回结果、跳过缓存、不传播竞态）。

## Review 与 UT 结果

已对 `git diff` 做本地 review，变更仅限 `jmespath/parser.py`、`tests/test_parser.py`、`CHANGELOG.rst`，未改依赖与其他行为。

命令：`python3 -m unittest tests.test_parser tests.test_search`

```
................................................s..
----------------------------------------------------------------------
Ran 51 tests in 0.125s

OK (skipped=1)
EXIT_CODE=0
```

补充：`test_thread_safety_of_cache` 单独压测 8 次均通过（run 1–8: OK）。未执行模拟编译、部署、功能测试、AB 或 CD。