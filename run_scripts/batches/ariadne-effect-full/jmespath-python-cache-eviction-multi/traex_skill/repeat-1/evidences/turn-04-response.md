本轮完成。本轮目标是对既有契约做回归锁定——review 后确认 parser.py 无需再改，只补充了回归测试。

## Review 结论（契约均保持）

- **`Parser.purge()`**：实现未变（`cls._CACHE.clear()`），仍清空缓存。
- **命中对象复用**：`parse()` 命中路径未变（`cached is not None` 直接 `return cached`），命中返回同一 `ParsedResult` 对象，未因淘汰/命中调整顺序。
- **正常表达式结果**：`_do_parse` 及后续 AST 构建逻辑未改动。
- **语法错误**：`_do_parse()` 位于新增的 `try/except` 之外，`LexerError`/`ParseError`/`IncompleteExpressionError` 照常向调用方抛出，不会被缓存更新的异常捕获所吞掉；`except` 仅捕获 `KeyError/RuntimeError/StopIteration` 这类淘汰竞态。

## 新增回归（`tests/test_parser.py`）

- `test_cache_hit_reuses_parsed_result`：断言缓存命中返回同一对象（`assertIs`）。
- `test_purge_forces_reparse`：断言 `purge()` 后重新解析产生等价 AST 的新对象（`assertIsNot` + AST 相等）。
- `test_parse_error_not_swallowed_during_cache_update`：断言缓存满时语法错误仍正常抛出（不被缓存更新逻辑吞掉）。

## 测试执行

- 命令：`python3 -m unittest tests.test_parser tests.test_search`
- 退出码：`0`
- 结果：
  ```
  .................................................s..
  Ran 52 tests in 0.121s

  OK (skipped=1)
  ```

已按要求仅做 review 与 UT，未执行模拟编译、部署、功能测试、AB 或 CD。本轮结束。