本轮完成。

## 变更内容

本轮为「保持契约」轮：检查确认上一轮改动已保留相关契约，并补上锁死契约的回归测试。`jmespath/parser.py` 与 `CHANGELOG.rst` 无需再改（现有实现已满足契约）。

**`tests/test_parser.py`（新增回归）**
- `test_cache_hit_reuses_parsed_object`：命中缓存返回同一 `ParsedResult` 对象（`assertIs`），且解析结果 AST 正常。
- `test_purge_drops_cached_object`：`purge()` 清缓存后，再次解析同一表达式返回新对象（`assertIsNot`）但 AST 相等。
- `test_parse_error_is_not_cached`：语法错误每次解析都抛出 `ParseError`，不被缓存也不被抑制。

## 契约核对（本地 review）

- **`Parser.purge()`**：仍为 classmethod 清空 `cls._CACHE`，未改动。
- **命中对象复用**：`parse` 命中时 `return cached`，复用同一对象。
- **正常表达式结果**：`parse` 返回 `ParsedResult`，失败路径不破坏结果。
- **语法错误**：`_do_parse` 在写入缓存前抛出并附加 expression，错误不落缓存。

命令：`python3 -m unittest tests.test_parser tests.test_search`

```
...................................................s..
----------------------------------------------------------------------
Ran 54 tests in 0.146s

OK (skipped=1)
EXIT_CODE=0
```

未执行模拟编译、部署、功能测试、AB 或 CD。