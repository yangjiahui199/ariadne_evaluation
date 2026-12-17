本轮完成。实际变更 review 如下：

## 变更内容

**`jmespath/parser.py`** — 缓存淘汰逻辑唯一实质改动：
```python
def _free_cache_entries(self):
    oldest_key = next(iter(self._CACHE))
    self._CACHE.pop(oldest_key, None)   # 原为 del self._CACHE[oldest_key]
```
- 保留有界缓存与默认上限 `_MAX_SIZE = 512`，保留 FIFO（`next(iter(...))` 取最早插入项），命中不调整顺序。
- 将 `del` 改为 `pop(key, None)`：当最老项已被另一执行者并发淘汰时不再抛 `KeyError`，淘汰竞争不影响表达式结果。

**`tests/test_parser.py`** — 新增回归 `TestParserCaching.test_cache_evicts_oldest_entry`：验证容量满时按 FIFO 淘汰最早项，且命中不改变淘汰顺序（含 `_MAX_SIZE` 的 try/finally 恢复与 `purge()` 清理）。

**`CHANGELOG.rst`** — 新增 Unreleased 条目记录该行为。

未触碰依赖与其它行为；`import random` 保留不动。

## 测试执行

- 命令：`python3 -m unittest tests.test_parser tests.test_search`
- 退出码：`0`
- 结果：
  ```
  .............................................s..
  Ran 48 tests in 0.129s

  OK (skipped=1)
  ```

已按要求仅做 review 与 UT，未执行模拟编译、部署、功能测试、AB 或 CD。本轮结束。