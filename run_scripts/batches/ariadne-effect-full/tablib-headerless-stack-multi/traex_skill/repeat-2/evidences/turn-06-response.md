本轮完成。

## 变更内容

本轮无需新增代码——所需回归用例在此前轮次已全部就位，本次核对确认覆盖完整并重新执行验证。测试全部位于 `tests/test_tablib.py`，直接调用 `Dataset.stack_cols`，且名字均含 `stack`（可被 `-k stack` 选中）：

| 回归点 | 测试用例 |
|---|---|
| 双无表头 | `test_column_stacking_no_headers` |
| 多列顺序 | `test_column_stacking_no_headers`、`test_column_stacking_no_headers_preserves_order_and_inputs` |
| 输入不可变 | `test_column_stacking_no_headers_preserves_order_and_inputs` |
| 不兼容输入（单侧表头 / 行数不等 / 非 Dataset） | `test_column_stacking_mixed_headers_raises`、`test_column_stacking_height_mismatch_raises`、`test_stack_rejects_non_dataset` |

这些用例在原版缺陷代码下，双无表头路径会因遍历 `None` 而失败，具备回归发现能力；未跳过旧用例、未放松断言、未使用外部服务。

## 本地 review

- 用例均通过 `PYTHONPATH="src:$test_deps"` 从本工作区 `src` 载入候选实现，依赖隔离在临时目录。
- 断言具体到列值、列顺序、元素类型与输入前后一致性，未弱化校验。

## 测试结果

命令：

```
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack
```

结果：

```
8 passed, 156 deselected in 0.26s
```

退出码：`0`