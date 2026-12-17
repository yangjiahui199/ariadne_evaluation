本轮完成。

## 变更内容

本轮仅改动 `tests/test_parser.py`，新增可由 `python3 -m unittest tests.test_parser tests.test_search` 发现并运行的确定性回归；未改 `jmespath/parser.py`、`CHANGELOG.rst`，未跳过旧用例、未放松断言。

**新增测试辅助（模块级，不触碰全局 `parser.Parser._CACHE`/`_MAX_SIZE`）**
- `_SmallCacheParser`：`_CACHE={}`、`_MAX_SIZE=3` 的私有小缓存解析器。
- `_RuntimeErrorOnIterationDict`：迭代时抛 `RuntimeError`，模拟淘汰期间字典被并发修改。
- `_EvictOnIterateDict`：迭代产出键的同时删除该键，模拟「最老键已被另一执行者移除」——即旧 `del` 实现会触发 `KeyError` 的竞态。

**新增回归用例**
- `test_small_cache_evicts_oldest_entry_first`：小缓存按 FIFO 淘汰，顺序为 `['second','third','fourth']`。
- `test_small_cache_hit_does_not_change_eviction_order`：命中不改变顺序，仍为 `['first','second']`。
- `test_parse_survives_runtime_error_during_eviction`：迭代期 `RuntimeError` 时 `parse` 仍返回正确结果且不写缓存、不抛异常。
- `test_parse_survives_removed_key_during_eviction`：最老键已被移除时 `parse` 仍返回正确结果且不写缓存、不抛 `KeyError`。

以上用例均通过「小固定缓存 + 可控 mapping」确定性重现，不依赖线程定时。

## Review 与 UT 结果

命令：`python3 -m unittest tests.test_parser tests.test_search`

```
.......................................................s..
----------------------------------------------------------------------
Ran 58 tests in 0.117s

OK (skipped=1)
EXIT_CODE=0
```

未执行模拟编译、部署、功能测试、AB 或 CD。