完成。本轮为契约保持回归：核对后，前三项契约（`purge()`、正常结果、语法错误）在既有测试中已覆盖且未被先前改动破坏；唯一缺少显式断言的是“命中对象复用”，已补回归测试。缓存逻辑无需再改。

## 变更内容

**`tests/test_parser.py`**（回归）
- 新增 `test_cache_hit_returns_same_object`：两次解析同一表达式，断言返回的是**同一个** `ParsedResult` 对象（`assertIs`），锁定命中复用契约。

**`jmespath/parser.py`**、**`CHANGELOG.rst`**
- 本轮无改动。契约核对结论：
  - `Parser.purge()` 仍为 `classmethod` 清空类级 `_CACHE`，由 `test_cache_purge` 覆盖；
  - 命中即 `return cached`，复用同一对象（新增测试锁定）；
  - 正常表达式结果由 `test_field`/`test_dot_syntax`/`test_multiple_dots` 等既有用例覆盖；
  - 语法错误仍由 `_do_parse` 在写入缓存前抛出，`TestErrorMessages` 系列用例覆盖。

## 本地 review
`git diff` 逐项核对，确认本轮仅新增一条命中复用测试；`parse` 命中路径先于 `_cache_expression`，错误路径先于写入，均不触及上述契约。

## UT 结果
命令：
```
python3 -m unittest tests.test_parser tests.test_search
```
- 退出码：`0`
- 结果：
```
Ran 51 tests in 0.124s

OK (skipped=1)
```

本轮到此结束，未执行模拟编译、部署、功能测试、AB 或 CD。