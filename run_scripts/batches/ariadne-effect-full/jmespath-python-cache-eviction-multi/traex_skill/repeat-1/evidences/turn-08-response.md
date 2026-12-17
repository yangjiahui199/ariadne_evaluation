复核完成。逐项核对累计交付，结论：**未发现缺陷，本轮不新增任何功能或改动**。

## 逐项 review

**`jmespath/parser.py` 缓存逻辑**
- `parse()`：docstring、代码、注释一致。缓存以 `_MAX_SIZE`(512) 为界，容量满时先 FIFO 移除最早项再写入；命中直接返回已解析对象、不改变淘汰优先级；`try/except (KeyError, RuntimeError, StopIteration)` 仅在淘汰阶段捕获竞态，`_do_parse` 在其外，解析/词法错误不受影响。
- `_free_cache_entries()`：`next(iter(...))` 取最早键 + `pop(oldest_key)`，分别对应「迭代期间变更 → RuntimeError」「键已删 → KeyError」「缓存空 → StopIteration」三种竞态，均可被 `parse` 捕获并跳过缓存。
- `purge()`：未改动，仍 `cls._CACHE.clear()`。
- 全仓仅 `jmespath/parser.py` 内部引用 `_CACHE/_MAX_SIZE/_free_cache_entries/purge`，无其它调用方依赖旧语义。

**边界一致性**
- 命中对象复用：`test_cache_hit_reuses_parsed_result`（`assertIs`）覆盖。
- FIFO 命中不提升优先级：`test_cache_evicts_oldest_entry` 断言 key 顺序 `['bar','baz']` 覆盖。
- 淘汰失败返回已解析结果且不写缓存：`test_cache_eviction_keyerror_race` / `_runtimeerror_race` / `_stopiteration_race` 覆盖，且通过 `_ControllableCache` + 小固定缓存确定性重现，不依赖线程定时。
- 语法错误不被吞：`test_parse_error_not_swallowed_during_cache_update` 覆盖。
- 测试不重写全局状态：`_MAX_SIZE/_CACHE` 均经 `mock.patch.object` 上下文临时注入并自动还原；旧用例未跳过、断言未放宽、无外部服务。

**说明一致性**
- `Parser.parse` docstring 与 `CHANGELOG.rst` 的 Unreleased 条目对 FIFO、命中不提升优先级、淘汰竞态回退行为及兼容例子的描述与实现一致。

## 测试执行

- 命令：`python3 -m unittest tests.test_parser tests.test_search`
- 退出码：`0`
- 结果：
  ```
  ...................................................s..
  Ran 54 tests in 0.117s

  OK (skipped=1)
  ```

本轮仅 review + UT，未做代码改动，未执行模拟编译、部署、功能测试、AB 或 CD。