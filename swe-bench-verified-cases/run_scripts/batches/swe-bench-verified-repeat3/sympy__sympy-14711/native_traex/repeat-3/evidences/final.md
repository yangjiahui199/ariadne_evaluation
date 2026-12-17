已修复并验证。

## 根因
`sum([N.x, 0 * N.x])` 从整数 `0` 开始累加，触发 `Vector.__radd__`（即 `Vector.__add__(0)`），而 `__add__` 无条件调用 `_check_vector(0)`，于是抛出 `TypeError`。

## 修改
`sympy/physics/vector/vector.py:58` 的 `Vector.__add__` 增加零值判断：

```python
def __add__(self, other):
    """The add operator for Vector. """
    if other == 0:
        return self
    other = _check_vector(other)
    return Vector(self.args + other.args)
```

这样 `0 + v`、`v + 0`、`v + Vector(0)` 均正确返回 `v`，而 `Vector + 非零标量` 仍按原行为抛出 `TypeError`；减法经由 `__add__` 也一并正常工作。

## 验证
- `.swe-bench/run-tests`：`test_vector.py` 4 项通过。
- 完整 `sympy/physics/vector` 测试套件：46 项全部通过。
- 手工回归检查通过：issue 原始复现、`0 + N.x`、`N.x + 0`、`S.Zero`、零向量互加、`N.x - 0`、`0 - N.x`，以及非向量标量仍被拒绝。

改动已保留在工作区，未修改测试文件。