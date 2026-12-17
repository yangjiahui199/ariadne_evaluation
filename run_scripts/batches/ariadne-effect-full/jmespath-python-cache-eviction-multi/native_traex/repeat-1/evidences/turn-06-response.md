本轮完成。仅改动 `tests/test_parser.py`（`parser.py`、`CHANGELOG.rst` 未动）。

## 变更内容（tests/test_parser.py）

新增两个可控 mapping 辅助类（用固定行为重现淘汰竞争，不依赖线程定时）：

- `_KeyErrorOnDeleteDict`：`__delitem__` 抛 `KeyError`，模拟「最老条目已被另一执行者删除」。
- `_RuntimeErrorOnIterateDict`：`__iter__` 抛 `RuntimeError`，模拟「迭代期间缓存大小变更」。

新增/改写回归用例（全部使用实例级 `p._CACHE` / `p._MAX_SIZE` 注入，不触碰 `parser.Parser` 全局状态）：

- `test_cache_evicts_oldest_entry`：小固定缓存（上限 4）验证 FIFO 顺序——满时仅淘汰最早项、命中不改变淘汰顺序、容量保持不变。
- `test_cache_eviction_race_returns_result_without_caching`：分别用 `_KeyErrorOnDeleteDict` 与 `_RuntimeErrorOnIterateDict` 触发淘汰竞争，断言正确解析结果仍返回、未被缓存、竞态不传播。不再 monkeypatch `_free_cache_entry`。
- `test_cache_hit_returns_same_object`：命中返回同一对象（`assertIs`），改用实例级缓存。

`test_cache_purge` 还原为原样（移除了上一轮加入的全局 `parser.Parser.purge()`/`addCleanup` 与 `len(_CACHE)` 断言）。

## 本地 review 结论

- 新用例全部通过实例属性 `p._CACHE`、`p._MAX_SIZE` 注入，而 `parse()`/`_free_cache_entry()` 本就经 `self._CACHE`/`self._MAX_SIZE` 访问，因此无需改 `parser.py` 即可隔离，**不改写测试全局状态**。
- 竞争用可控 mapping 确定性复现，**不依赖线程定时**；未跳过旧用例、未放松断言、未使用外部服务。
- 辅助类不继承 `TestCase`，不会被 unittest 误采集为用例。
- 逐条验证通过：`TestParserCaching` 6 项全绿，含 `test_cache_purge`、`test_compile_lots_of_expressions`、`test_thread_safety_of_cache` 原有用例。

## 单元测试结果

**命令：** `python3 -m unittest tests.test_parser tests.test_search`

**退出码：** `0`

**结果：**
```
Ran 50 tests in 0.107s

OK (skipped=1)
```

仅做了 review 和 UT，未执行模拟编译、部署、功能测试、AB 或 CD。本轮结束。