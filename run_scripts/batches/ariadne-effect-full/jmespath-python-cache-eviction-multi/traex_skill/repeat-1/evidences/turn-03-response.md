本轮完成。实际变更 review：

## 变更内容

**`jmespath/parser.py`**
- `parse()` 改为「先淘汰、后写入」，并把缓存更新整体包进 `try/except`：
  ```python
  try:
      if len(self._CACHE) >= self._MAX_SIZE:
          self._free_cache_entries()
      self._CACHE[expression] = parsed_result
  except (KeyError, RuntimeError, StopIteration):
      # 并发解析在淘汰期间改动了缓存：不缓存本次结果、不向调用方传播竞态
      pass
  return parsed_result
  ```
  语义：缓存满时先取出最早插入项再写入新结果；若淘汰期间发生竞态（键已删除 → `KeyError`、迭代期间字典变更 → `RuntimeError`、缓存已空 → `StopIteration`），直接返回正常解析结果，且因淘汰失败发生在写入之前，本次结果不会被写入缓存。
- `_free_cache_entries()` 由 `pop(oldest_key, None)` 改为 `pop(oldest_key)`：让「键已被并发删除」能被 `KeyError` 检出（否则会被静默吞掉，进而仍写入缓存，不符合本轮要求）。

**`tests/test_parser.py`**
- 新增 `test_cache_eviction_race_returns_result_without_caching`：用 `mock.patch.object` 分别注入 `KeyError`/`RuntimeError`/`StopIteration`，断言 `parse()` 仍返回正常结果、不抛异常、且结果未被写入缓存。
- 保留上一轮 FIFO 回归 `test_cache_evicts_oldest_entry`。

**`CHANGELOG.rst`**
- 更新 Unreleased 条目描述上述行为。

依赖与其它行为未改动。解析错误（`LexerError`/`ParseError` 等）在 try 块之外抛出，不受影响。

## 测试执行

- 命令：`python3 -m unittest tests.test_parser tests.test_search`
- 退出码：`0`
- 结果：
  ```
  ..............................................s..
  Ran 49 tests in 0.113s

  OK (skipped=1)
  ```

另将 `TestParserCaching` 连跑 5 次均为 `OK`，无偶发。已按要求仅做 review 与 UT，本轮结束。