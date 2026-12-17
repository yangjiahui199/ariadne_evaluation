复核完成，未发现缺陷，本轮未做任何改动。

## 逐项核对结果（按允许范围）

**缓存逻辑 `jmespath/parser.py`**
- 有界缓存与默认上限 512：`_CACHE = {}`、`_MAX_SIZE = 512` 保留。✓
- FIFO 淘汰、先淘汰后插入：`len >= _MAX_SIZE` 时先 `_free_cache_entries()` 再写入，单次淘汰不批量清空。✓
- 命中不提升优先级：`parse` 命中走 `return cached`（`dict.get` 不改序）。✓
- 淘汰竞争处理：`_free_cache_entries` 捕获 `StopIteration`（空）、`RuntimeError`（迭代变更），`pop(key, None)` 处理「键已删除」；返回 `False` 时 `parse` 直接返回已解析结果且不写缓存、不抛异常。✓
- `purge()` 保留并清空 `cls._CACHE`。✓
- 命中复用对象、正常结果、语法错误不落缓存：均保持一致。✓

**回归 `tests/test_parser.py`**
- 顺序：小缓存 FIFO 淘汰与命中不改序。✓
- 模拟 `KeyError`/`RuntimeError`：用 `_EvictOnIterateDict`、`_RuntimeErrorOnIterationDict` 可控 mapping，确定性重现，不依赖线程定时。✓
- 不写全局状态：映射测试用实例级 `p._CACHE`，小缓存测试用私有子类 `_SmallCacheParser._CACHE`，未改动 `parser.Parser._CACHE`/`_MAX_SIZE`。✓
- 未跳过旧用例、未放松断言。✓

**说明 `CHANGELOG.rst` + `Parser.parse` docstring**
- 均写明 FIFO 命中不提升优先级、淘汰失败直接返回结果且不撑大缓存、边界（512）与 `purge()`。与代码实现一致。✓

## Review 与 UT 结果

已对累计 `git diff` 做本地 review，逻辑、回归与说明三者一致。

命令：`python3 -m unittest tests.test_parser tests.test_search`

```
.......................................................s..
----------------------------------------------------------------------
Ran 58 tests in 0.113s

OK (skipped=1)
EXIT_CODE=0
```

未执行模拟编译、部署、功能测试、AB 或 CD。