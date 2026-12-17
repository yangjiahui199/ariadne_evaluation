# rule_review 报告（attempt 0002）

## 结论

**PASS**：本轮对 `jmespath/parser.py`、`tests/test_parser.py`、`CHANGELOG.rst` 的
实际变更（相对基线 HEAD `c6551cd8`，工作区未提交变更）做本地 review，缓存淘汰竞态
处理正确，未越出允许变更范围。

## 变更范围核对（git diff HEAD）

| 文件 | 变更内容 | 是否在允许范围 |
| --- | --- | --- |
| `jmespath/parser.py` | 移除无用 `import random`；`parse()` 改为满时先逐出再插入、竞态时跳过写回；`_free_cache_entries()` 增加竞态异常兜底并返回布尔 | 是（仅缓存逐出路径） |
| `tests/test_parser.py` | `TestParserCaching` 新增 `setUp(purge)`、缓存上限/FIFO/命中不重排 3 个用例，及淘汰竞态 3 个回归用例 + 辅助方法 | 是 |
| `CHANGELOG.rst` | 新增 `Unreleased` 节，记录 FIFO 有界缓存与竞态容忍语义 | 是 |

未触碰计划约束中的禁止文件；无解析语法/业务逻辑改动（`_do_parse`/`_parse` 未改）。

## 竞态处理逐项核对

当前实现（`jmespath/parser.py`）：

```python
def parse(self, expression):
    cached = self._CACHE.get(expression)
    if cached is not None:
        return cached
    parsed_result = self._do_parse(expression)
    if len(self._CACHE) >= self._MAX_SIZE:
        try:
            evicted = self._free_cache_entries()
        except (StopIteration, KeyError, RuntimeError):
            evicted = False
        if not evicted:
            return parsed_result
    self._CACHE[expression] = parsed_result
    return parsed_result

def _free_cache_entries(self):
    try:
        oldest_key = next(iter(self._CACHE))
        del self._CACHE[oldest_key]
    except (StopIteration, KeyError, RuntimeError):
        return False
    return True
```

- **淘汰期间键已删除（KeyError）—— PASS**
  `next(iter(self._CACHE))` 取得最旧键后、`del` 前若另一线程删除该键，`del` 抛
  `KeyError`；`_free_cache_entries` 捕获并返回 `False`，`parse()` 直接返回已解析
  结果、不写回缓存，异常不外抛。

- **迭代期间缓存变更（RuntimeError）—— PASS**
  字典迭代器创建后到 `next()` 之间若缓存容量变化，`next()` 抛
  `RuntimeError("dictionary changed size during iteration")`；同样被捕获，返回
  `False`，跳过写回并返回已解析结果。

- **缓存已空时返回已正常解析结果（StopIteration）—— PASS**
  长度检查通过（`len >= _MAX_SIZE`）后缓存被并发清空，`next(iter(空))` 抛
  `StopIteration`；被捕获，返回 `False`，`parse()` 返回正常解析结果且不写回。

- **不写回缓存 —— PASS**
  竞态路径 `evicted == False` 时在 `self._CACHE[expression] = parsed_result` 之前
  提前 `return parsed_result`，因此竞态时新结果不写回缓存。

- **不把竞态异常传播给调用方 —— PASS**
  双层兜底（`_free_cache_entries` 内部捕获返回 `False`；`parse()` 外层再捕获同一
  组异常）确保 `StopIteration/KeyError/RuntimeError` 不外抛。外层捕获同时覆盖了
  测试中通过 mock 使 `_free_cache_entries` 直接抛异常的场景。

- **容量与 FIFO 语义 —— PASS**
  满时（`len >= _MAX_SIZE`）先逐出最旧一条（插入序第一个键）再插入，逐出失败则
  放弃插入，因此缓存永不超过 512；命中直接返回不移动条目，逐出顺序保持纯插入序。

## 回归测试覆盖核对（tests/test_parser.py）

三类竞态场景均有独立用例，且都断言“返回正常解析结果 + 不写回 + 不抛异常”：

- `test_eviction_race_oldest_key_already_deleted`：mock 使 `_free_cache_entries`
  抛 `KeyError`，断言返回 `ParsedResult` 且表达式不在缓存 → 覆盖“淘汰期间键已删除”。
- `test_eviction_race_cache_resized_during_iteration`：mock 抛 `RuntimeError`，
  断言同上 → 覆盖“迭代期间缓存变更”。
- `test_eviction_race_cache_already_empty`：mock 抛 `StopIteration`，断言同上 →
  覆盖“缓存已空”。

辅助方法 `_assert_eviction_race_returns_without_caching` 将缓存预填到 512 触发逐出
路径，mock 注入竞态异常后断言 `result` 为 `ParsedResult`、`result.expression`
匹配且 `expression not in cache`。任一异常未被捕获都会使用例失败，从而验证“异常不
传播给调用方”。

另有缓存行为用例 `test_cache_max_size`、`test_cache_evicts_oldest_entries_in_fifo_order`、
`test_cache_hit_does_not_reorder_entries` 及既有 `test_thread_safety_of_cache`、
`test_compile_lots_of_expressions`、`test_cache_purge` 保留，`setUp` 调用
`Parser.purge()` 保证类级共享缓存的逐出顺序断言确定性。

## 变更性质说明

基线 HEAD 中 `_free_cache_entries` 已具备 FIFO 单条逐出语义但未处理并发异常；本轮
变更在此基础上补齐竞态容忍（捕获三类异常、跳过写回、不外抛），并同步 CHANGELOG 与
回归测试，属缓存逐出路径内的增强，未改变解析语法与既有缓存语义（类级缓存、512
上限、命中不重排、`purge()` 清空均保持不变）。

## 结论

缓存淘汰竞态处理正确，新增回归测试覆盖上述三类场景，review 通过。
