完成。本轮改动已本地 review，并按要求执行 UT。

## 变更内容

**`jmespath/parser.py`**（缓存逻辑）
- `_free_cache_entries` 改为 FIFO 淘汰：用 `next(iter(self._CACHE))` 取最早插入的键，再用 `self._CACHE.pop(key, None)` 移除。
- 淘汰容忍并发竞争：空缓存（`StopIteration`）或迭代期间被其他执行者改动（`RuntimeError`）时直接返回；键已被其他线程移除时 `pop(..., None)` 不抛异常，因此缓存淘汰不会影响表达式结果。
- 保留 `_CACHE = {}`、`_MAX_SIZE = 512` 有界缓存及默认上限不变；命中仍直接返回，不调整顺序；单条淘汰，不大量清空。
- 更新了 `_CACHE`/`_MAX_SIZE` 上方注释以说明 FIFO 语义。

**`tests/test_parser.py`**（回归）
- `test_cache_eviction_is_fifo`：填满 512 项后再插入一项，断言只淘汰最早插入的 `expr0`、保留 `expr1` 与新项、容量仍为 512（同时覆盖“不大量清空”）。
- `test_free_cache_entries_tolerates_empty_cache`：空缓存下连续调用淘汰不抛异常。

**`CHANGELOG.rst`**
- 新增 `Unreleased` 条目，说明 FIFO 淘汰与并发容忍。

## 本地 review
通过 `git diff` 逐项核对上述三处改动，确认范围仅限允许文件、依赖与无关行为不变、无残留调试代码。

## UT 结果
命令：
```
python3 -m unittest tests.test_parser tests.test_search
```
- 退出码：`0`
- 结果：
```
Ran 49 tests in 0.113s

OK (skipped=1)
```

本轮到此结束，未执行模拟编译、部署、功能测试、AB 或 CD。