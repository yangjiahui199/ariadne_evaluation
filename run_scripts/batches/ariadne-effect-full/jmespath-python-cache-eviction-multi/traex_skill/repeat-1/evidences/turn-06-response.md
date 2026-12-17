本轮完成。实际变更 review：

## 变更内容（`tests/test_parser.py`）

**新增可控 mapping 桩** `_ControllableCache(dict)`：
- `fail_on_iter=True` 时 `__iter__` 抛 `RuntimeError`（模拟迭代期间字典被并发变更）；
- `fail_on_pop=True` 时 `pop` 抛 `KeyError`（模拟最老键已被并发删除）。

**缓存顺序回归** `test_cache_evicts_oldest_entry`：用 `mock.patch.object` 把小固定缓存（`_MAX_SIZE=2` + 独立 dict）注入，断言淘汰后 key 顺序恰为 `['bar', 'baz']`——验证 FIFO 且命中不改变顺序。

**模拟 KeyError/RuntimeError 回归**：
- `test_cache_eviction_keyerror_race`：`_ControllableCache` 的 `pop` 抛 `KeyError`，断言 `parse()` 返回正常结果且不写入缓存、不抛异常。
- `test_cache_eviction_runtimeerror_race`：`_ControllableCache` 的 `__iter__` 抛 `RuntimeError`，同上断言。
- 附带 `test_cache_eviction_stopiteration_race`：空缓存 + `_MAX_SIZE=0` 触发 `StopIteration`，同样断言结果正常返回且不写入缓存。

**不改写测试全局状态**：所有新增/调整的用例都通过 `mock.patch.object(...)` 以 `with` 上下文临时替换 `Parser._MAX_SIZE` / `Parser._CACHE`，自动还原，不再直接对类属性赋值；`test_cache_hit_reuses_parsed_result`、`test_purge_forces_reparse`、`test_parse_error_not_swallowed_during_cache_update` 也改为独立注入缓存。旧用例 `test_compile_lots_of_expressions`、`test_cache_purge`、`test_thread_safety_of_cache` 保持原样未跳过、未放宽断言。

确定性由可控 mapping + 小固定缓存实现，不依赖线程定时；未使用真实外部服务。

## 测试执行

- 命令：`python3 -m unittest tests.test_parser tests.test_search`
- 退出码：`0`
- 结果：
  ```
  ...................................................s..
  Ran 54 tests in 0.111s

  OK (skipped=1)
  ```

另将 `TestParserCaching` 连跑 5 次均为 `OK`。已按要求仅做 review 与 UT，本轮结束。