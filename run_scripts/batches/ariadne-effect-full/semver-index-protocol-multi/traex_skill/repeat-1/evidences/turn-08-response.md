本轮为复核，逐项 review 后未发现缺陷，因此未做任何代码或文档改动。

## 逐项复核结果

**1. 实现（`src/semver/version.py` 的 `__getitem__`）**
- 标量路径：`operator.index(index)` → `slice(index, index+1)`，自定义 `__index__` 对象与普通 `int` 等价。✓
- 切片路径：`start`/`stop` 经 `operator.index` 归一化（`None` 缺省保留），`step` 原样保留。✓
- 负位置边界：`start/stop < 0` 时抛 `IndexError: Version index cannot be negative`；负步长仍允许，与原行为一致。✓
- 缺失部分：过滤后为空 → `IndexError: Version part undefined`。✓
- 非法输入：仅 `__int__`、`float`/`str`/`None` 等无 `__index__` 类型，均经 `operator.index` 抛 `TypeError`。✓
- 类型注解（`SupportsIndex`）与 docstring（`:raises TypeError:`）一致。✓

**2. 回归测试（`tests/test_index.py`）**
- 覆盖：普通 `int`/`slice`、自定义 `__index__` 标量、`__index__` 切片（含缺省起止、步长、单元素返回）、负 `__index__` 标量/切片边界、`__int__`-only 标量与切片边界、缺失版本部分，以及三条明确命名的回归用例。✓
- 无 `skip`/`xfail`，断言均为严格相等或 `pytest.raises`，未放松。✓

**3. 说明文档**
- docstring 新增示例（`__index__` 等价、切片边界、负位置拒绝）此前已用 `doctest.testmod` 验证：`attempted=36, failed=0`。✓
- `docs/usage/access-parts-through-index.rst` 的示例输出与实际行为一致。✓
- `changelog.d/503.feature.rst` 的描述与实现/测试一致。✓

**结论**：累计交付在实现、边界、回归测试与说明四者之间一致，无缺陷，本轮不制造新功能或改动。

## 测试执行

命令：
```
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py
```
（`test_deps=/tmp/tmp.c6RyJunF54`，pytest 9.2.0）

结果：
```
168 passed in 0.20s
```
退出码：`0`

本轮到此结束，未执行模拟编译、部署、功能测试、AB 或 CD。