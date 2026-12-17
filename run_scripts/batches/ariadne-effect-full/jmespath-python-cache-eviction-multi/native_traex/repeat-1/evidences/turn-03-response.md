本轮完成。变更与 review 结果如下。

## 变更内容

**`jmespath/parser.py`（缓存逻辑）**
- `parse()` 改为「先淘汰、后写入」：缓存达到上限时，在 `try` 中执行淘汰；若淘汰抛出 `KeyError` / `RuntimeError` / `StopIteration`，直接返回已解析结果，**不再写入缓存**，也不把竞态抛给调用方。
- `_free_cache_entry()` 采用 `next(iter(self._CACHE))` + `del` 的读-删式 FIFO 淘汰——这正是产生三类竞态（键已删除、迭代期间变更、缓存已空）的位置，由 `parse()` 统一兜底。
- 未使用的 `import random` 已移除（无残留引用），`_CACHE = {}` 保持默认上限 512。

**`tests/test_parser.py`（回归）**
- 新增 `test_cache_eviction_race_returns_result_without_caching`：填满缓存后，分别模拟 `KeyError`、`RuntimeError`、`StopIteration` 三种淘汰竞态，断言解析结果仍正确返回、且未被写入缓存。

**`CHANGELOG.rst`**
- 将 Unreleased 拆为两条：FIFO 有界淘汰；淘汰竞态时返回结果而不缓存、不传播。

## 本地 review 结论
- 捕获的 `(KeyError, RuntimeError, StopIteration)` 与需求的三类竞态一一对应（键已删除→`KeyError`，迭代期间变更→`RuntimeError`，缓存已空→`StopIteration`）。
- `_free_cache_entry` 重命名后无残留旧引用（`_free_cache_entries` 全库无匹配）。
- `test_thread_safety_of_cache` 连续 20 次通过。
- 32 线程、上限 64、连续 10 轮高压压测：无异常传播，缓存始终稳定在 64（有界）。

## 单元测试结果

**命令：** `python3 -m unittest tests.test_parser tests.test_search`

**退出码：** `0`

**结果：**
```
Ran 49 tests in 0.123s

OK (skipped=1)
```

仅做了 review 和 UT，未执行模拟编译、部署、功能测试、AB 或 CD。本轮结束。