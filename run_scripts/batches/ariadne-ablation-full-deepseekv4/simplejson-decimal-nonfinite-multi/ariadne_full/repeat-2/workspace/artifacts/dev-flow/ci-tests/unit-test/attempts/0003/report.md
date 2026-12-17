# unit_test 执行结果（attempt 0003）

结论：**通过**（exit_code=0，真实覆盖率已生成并核验）。

## 命令与结果

```bash
python3 setup.py build_ext --inplace
python3 -m unittest discover -s simplejson/tests
```

build_ext 退出码 0（见 `build_ext.log`），生成 `simplejson/_speedups.cpython-311-x86_64-linux-gnu.so`；unittest 输出：

```
Ran 232 tests in 0.507s

OK (skipped=30)
```

- 退出码：0（全部通过）。
- 30 个 skip 为套件中与运行环境/可选依赖相关的既有跳过（非本修复引入的失败）。
- 相对 attempt 0002（229 tests），本次多出 3 个用例，为本轮增补的有限 Decimal 精度/尾零与普通 float 无漂移用例（`test_decimal_preserves_trailing_zeros` / `test_decimal_preserves_precision_nested` / `test_float_no_drift`，AC-12/AC-13）。

## 真实覆盖率（coverage.py 7.17.5，含 branch）

覆盖范围：`simplejson` 包内 Python 源码，排除 `simplejson/tests/*`（见 `coverage_scope.json`）。测量命令对全量套件（C 后端 + `NoExtensionTestSuite` 纯 Python 后端各一遍）执行，共 470 tests：

```bash
python3 -m coverage run --source=simplejson --branch --omit='simplejson/tests/*' \
  -m simplejson.tests._cibw_runner .
# Ran 470 tests in 3.753s  OK (skipped=71)
```

| 口径 | 数值 | 分子/分母 |
| --- | --- | --- |
| statement | 83.57% | 829 / 992 |
| line | 83.57% | 829 / 992 |
| branch | 86.42% | 420 / 486 |

- 原始报告：`coverage_report.txt`、`coverage.json`、`.coverage`（数据文件）、`htmlcov/index.html`。
- 计划未设定覆盖率阈值；本报告按真实测量口径报告，不编造“达到某阈值”，也未缩小统计 scope（`ordered_dict.py`/`tool.py` 未被 UT 触达，如实计 0%，保留在分母中）。

## 有限 Decimal 精度与尾零（AC-12 / REQ-1，本轮重点）

`use_decimal=True` 时有限 Decimal 走 `str(value)`/`PyObject_Str`，未经 `float()`：

- `Decimal('1.50')` → `'1.50'`（而非 `'1.5'`）；
- `1.0`/`10.00`/`100.500`/`1.10`/`2.00`/`0.10000000000000000001`/`1E+2`/`-0.000`/`1234567890.1234567890`/`500` 输出均等于 `str(d)`；
- 尾零在 list/dict 值位置与 dict 键位置均保留（`[Decimal('1.50')]` → `[1.50]`、`{d: 'x'}` → `{"1.50": "x"}`）。

## 普通 float 无漂移（AC-13 / REQ-9）

- `floatstr`（encoder.py）与 `encoder_encode_float`（_speedups.c）均未改动。
- 代表性普通 float：`1.5`→`'1.5'`、`3.1`→`'3.1'`、`-2.5`→`'-2.5'`、`0.0`→`'0.0'`、`1617161771.7650001` 往返一致；`inf`/`-inf`/`nan` 在 `allow_nan=True` 下输出 `Infinity`/`-Infinity`/`NaN`，与既有语义一致。
- 现有 `test_float.py` 全部通过。

## C 编码器启用与接线核验（AC-10 / REQ-8 / CON-3）

```python
import simplejson, simplejson.encoder, simplejson.scanner
from simplejson._speedups import make_encoder, make_scanner
assert simplejson.encoder.c_make_encoder is make_encoder   # True
assert simplejson.scanner.c_make_scanner is make_scanner   # True
```

- `c_make_encoder is make_encoder`：True；`c_make_scanner is make_scanner`：True；二者均非 None。
- C 编码器默认启用，未以禁用 C 扩展或强制回退到纯 Python 作为手段（CON-3 满足）。`_toggle_speedups(False)` 后 `c_make_encoder is None`，`_toggle_speedups(True)` 后恢复 `c_make_encoder is make_encoder`。

## C / 纯 Python 后端一致性（AC-6 / AC-11）

对 132 组场景做 C 后端与纯 Python 后端输出比较：

- 有限 Decimal 值/键（44 组，含尾零与高精度样例）：两后端均等于 `str(d)`，0 处不匹配；
- 非有限 Decimal（80 组：`NaN`/`sNaN`/`Infinity`/`-Infinity` × 四种策略 default/allow_nan=False/ignore_nan=True/allow_nan=True × 值/list/dict/嵌套/键位置，键位置排除不可哈希的 sNaN）：两后端 0 处不匹配——`allow_nan=False` 抛 `ValueError`、`ignore_nan=True` 输出 `null`、`allow_nan=True` 输出规范 token（sNaN→`NaN`）；
- 普通 float（8 组）：两后端一致。

`use_decimal=False` 时非有限 Decimal 在两后端均仍抛 `TypeError`（走 default() 路径），不相关行为未变（AC-7）。

## 结论

unit_test 通过：退出码 0，232 tests OK，真实覆盖率报告已生成并核验（statement/line 83.57%，branch 86.42%），有限 Decimal 精度/尾零保留、普通 float 无漂移、C 编码器接线有效且与纯 Python 后端行为一致。
