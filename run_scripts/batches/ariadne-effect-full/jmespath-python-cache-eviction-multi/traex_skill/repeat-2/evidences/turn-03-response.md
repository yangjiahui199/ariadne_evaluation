完成。本轮实现淘汰竞争的确定性处理，并完成本地 review 与 UT。

## 变更内容

**`jmespath/parser.py`**（缓存逻辑）
- 新增 `_cache_expression`：写入前先判断容量，满则先淘汰；若淘汰发生竞态则**跳过写入**，随后 `parse` 仍返回已解析结果。
- `_free_cache_entries` 改为返回 `True/False` 显式报告淘汰是否干净完成，三种竞态均返回 `False` 且不抛异常：
  - 缓存已空（`StopIteration`）
  - 迭代期间缓存被并发改动（`RuntimeError`）
  - 最老键已被其他执行者删除（`pop(key, None) is None`）
- 保持 `_CACHE = {}`、`_MAX_SIZE = 512`，FIFO 单条淘汰、命中不调整顺序、不大量清空。

**`tests/test_parser.py`**（回归）
- `test_cache_eviction_is_fifo`：满容量后单条淘汰最早插入项。
- `test_free_cache_entries_reports_race_on_empty_cache`：空缓存下淘汰返回 `False` 且不抛异常。
- `test_parse_skips_cache_write_on_eviction_race`：模拟淘汰竞态，断言仍返回正确解析结果、且结果未写入缓存、竞态未传播。

**`CHANGELOG.rst`**
- 更新 `Unreleased` 条目，说明淘汰竞态时“返回结果但不写缓存”。

## 本地 review
`git diff` 逐项核对，确认改动仅限允许文件；淘汰先于写入的顺序与“取出最早一项再加入新结果”一致；三种竞态路径均正确短路到 `return False`，无异常外泄。

## UT 结果
命令：
```
python3 -m unittest tests.test_parser tests.test_search
```
- 退出码：`0`
- 结果：
```
Ran 50 tests in 0.117s

OK (skipped=1)
```

本轮到此结束，未执行模拟编译、部署、功能测试、AB 或 CD。