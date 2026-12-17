完成。本轮为 `Parser.parse cache` 增补可由既有 UT 命令发现的自动化回归，含缓存顺序与 KeyError/RuntimeError 模拟，全部通过。

## 变更内容

**`jmespath/parser.py`**（缓存逻辑）
- `_free_cache_entries` 增加对 `pop` 抛 `KeyError` 的容忍（模拟“最老键已被其他执行者删除”的竞态），返回 `False` 使 `_cache_expression` 跳过写入，结果照常返回且不传播竞态。

**`tests/test_parser.py`**（回归，均可被 `python3 -m unittest tests.test_parser tests.test_search` 发现并运行）
- 新增 `_RacingCache`（可控 mapping，`iter_error` 模拟迭代期间变更 → `RuntimeError`；`pop_error` 模拟键已删除 → `KeyError`）。
- `test_cache_eviction_preserves_insertion_order`：小固定缓存（`_MAX_SIZE=3`）验证 FIFO 插入顺序与最旧项淘汰（`['a','b','c']` → 插入 `d` 后 `['b','c','d']`）。
- `test_parse_survives_keyerror_during_eviction`：模拟 `KeyError`，断言结果正常返回可用、未写入缓存、竞态未外泄。
- `test_parse_survives_runtimeerror_during_eviction`：模拟 `RuntimeError`，断言同上。
- 三个新用例均在 `try/finally` 中保存并恢复 `Parser._CACHE`、`Parser._MAX_SIZE`，不改写测试全局状态。

未跳过旧用例、未放松断言、未使用真实外部服务。

## 本地 review
`git diff` 逐项核对：改动仅限 `jmespath/parser.py` 缓存逻辑与 `tests/test_parser.py` 回归；新测试确定性触发竞态路径（非线程定时），并断言“返回结果 / 不写缓存 / 不传播竞态”三点契约。

## UT 结果
命令：
```
python3 -m unittest tests.test_parser tests.test_search
```
- 退出码：`0`
- 结果：
```
Ran 54 tests in 0.124s

OK (skipped=1)
```

补充核对：三条新增回归用 `-v` 单独运行，均 `ok`，退出码 `0`。

本轮到此结束，未执行模拟编译、部署、功能测试、AB 或 CD。