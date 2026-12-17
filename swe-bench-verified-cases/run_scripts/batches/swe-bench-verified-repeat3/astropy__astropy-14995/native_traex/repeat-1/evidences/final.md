修复完成。

## 问题根因

`NDArithmeticMixin._arithmetic_mask` 只处理了“第一个操作数无 mask”的情况，遗漏了“第一个操作数有 mask、第二个操作数无 mask”的情况，于是把 `None` 直接传给了 `handle_mask` 回调（如 `np.bitwise_or`），导致 `TypeError: unsupported operand type(s) for |: 'int' and 'NoneType'`。

## 修改

`astropy/nddata/mixins/ndarithmetic.py:523` — 当另一个操作数没有 mask 时，直接复制已有 mask：

```python
elif operand is None or operand.mask is None:
    return deepcopy(self.mask)
```

这与 `_arithmetic_mask` 文档中已有的语义（“If only one mask was present this mask is returned”）一致，也与 v5.2 行为一致。同时保持 `handle_mask=None`、两者都无 mask、两者都有 mask（调用回调）等分支不变。

`astropy/nddata/mixins/tests/test_ndarithmetic.py` — 新增回归测试 `test_arithmetics_data_mask_with_missing_mask`，覆盖 issue 中的三种失败场景（mask × 标量、mask × 无 mask、无 mask × mask），并验证结果 mask 是副本而非引用。

## 验证

- issue 中的复现脚本：`mask * const` 和 `mask * nomask` 现在均正确返回原 mask，其余用例不变。
- 额外检查了 `add/subtract/multiply/divide` 以及类方法调用路径，均正确传播 mask。
- `.swe-bench/run-tests`：`test_ndarithmetic.py` 全部 180 个测试通过。
- 完整 `astropy/nddata` 测试套件：855 个测试全部通过。