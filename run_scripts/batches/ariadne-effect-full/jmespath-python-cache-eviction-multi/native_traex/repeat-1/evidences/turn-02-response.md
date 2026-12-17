本轮完成。变更与 review 结果如下。

## 变更内容

**`jmespath/parser.py`（缓存逻辑）**
- `import random` → `from collections import OrderedDict`（`random` 已无引用）。
- `_CACHE = {}` → `_CACHE = OrderedDict()`，注释同步说明 FIFO 淘汰语义。
- `_free_cache_entries()`（`next(iter(...))` + `del`，并发下会 `KeyError`）→ `_free_cache_entry()`，改用 `self._CACHE.popitem(last=False)`：单步原子地取出最早插入项，消除了「读键—删除」两步之间的竞争。
- `parse()` 保持原有「先写入、超限再淘汰」结构（`> _MAX_SIZE` 时删一项），在并发下同样能维持上界，不大量清空；命中走 `get` 早返回，不调整顺序。

**`tests/test_parser.py`（回归）**
- 新增 `test_cache_evicts_oldest_entry`：填满 `_MAX_SIZE` 后，命中最老项不改变淘汰顺序，再解析新表达式仅淘汰最早一项并保持容量上限。

**`CHANGELOG.rst`**
- 顶部新增 `Unreleased` 条目，描述 FIFO 淘汰与并发淘汰容错。

## 本地 review 结论
- `random` 导入确实已无引用，移除安全。
- `_free_cache_entries` → `_free_cache_entry` 仅 parser.py 内部引用，调用点已同步更新。
- 修复前基线复现：`test_thread_safety_of_cache` 失败（`KeyError('Wtj')`、`KeyError('uQF')`）。
- 修复后：该测试 20 次循环全部通过；额外 32 线程、上限 64 的高压并发压测无异常、缓存稳定在 64（有界）。

## 单元测试结果

**命令：** `python3 -m unittest tests.test_parser tests.test_search`

**退出码：** `0`

**结果：**
```
Ran 48 tests in 0.116s

OK (skipped=1)
```

仅做了 review 和 UT，未执行模拟编译、部署、功能测试、AB 或 CD。本轮结束。