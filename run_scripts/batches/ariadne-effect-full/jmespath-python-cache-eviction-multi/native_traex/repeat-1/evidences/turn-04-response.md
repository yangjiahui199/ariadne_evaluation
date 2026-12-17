本轮完成。本轮契约本身无需改动 `parser.py`——现有实现已保留这些行为，因此只补了回归测试并做了本地 review。

## 变更内容

**`tests/test_parser.py`（回归）**
- 新增 `test_cache_hit_returns_same_object`：断言同一表达式两次 `parse` 返回的是**同一个对象**（`assertIs`，锁定命中对象复用契约）。
- 增强 `test_cache_purge`：`purge()` 后断言 `_CACHE` 长度为 0（锁定清缓存契约），并加 `purge()`/`addCleanup` 保证确定性。

**`jmespath/parser.py`、`CHANGELOG.rst`** 本轮未改动。

## 本地 review 结论（四项契约均保留）

1. **`Parser.purge()`**：未改动，仍 `cls._CACHE.clear()`；新增测试锁定清空行为。
2. **命中对象复用**：`parse()` 的命中路径 `cached = self._CACHE.get(expression); if cached is not None: return cached` 直接返回缓存对象，未做拷贝；新增 `assertIs` 测试锁定。
3. **正常表达式结果**：`_do_parse`/`_parse` 未改动，`ParsedResult.parsed` 与 `search()` 契约不变，既有测试全部通过。
4. **语法错误**：`_do_parse` 仍在 `try/except` 之外，`LexerError`/`ParseError`/`IncompleteExpressionError` 照常抛出并带 `expression` 属性；`TestErrorMessages` 全部通过。新增的 `try/except (KeyError, RuntimeError, StopIteration)` 只包裹淘汰步骤，不会吞掉解析异常。

## 单元测试结果

**命令：** `python3 -m unittest tests.test_parser tests.test_search`

**退出码：** `0`

**结果：**
```
Ran 50 tests in 0.114s

OK (skipped=1)
```

仅做了 review 和 UT，未执行模拟编译、部署、功能测试、AB 或 CD。本轮结束。