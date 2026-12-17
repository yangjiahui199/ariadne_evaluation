# unit_test 执行结果（attempt 0004）

结论：**通过**（exit_code=0，真实覆盖率已生成并核验）。

## 命令与结果

```bash
python3 setup.py build_ext --inplace
python3 -m unittest discover -s simplejson/tests
```

build_ext 退出码 0（见 `build_ext.log`），生成 `simplejson/_speedups.cpython-311-x86_64-linux-gnu.so`；unittest 输出：

```
Ran 233 tests in 0.559s

OK (skipped=30)
```

- 退出码：0（全部通过）。
- 30 个 skip 均为套件中与运行环境/可选依赖相关的既有跳过（frozendict 不可用、heap types 需 Python 3.13+、refcount leak 需 debug build、subinterpreters 需 Python 3.12+），**无任何 Decimal 用例被跳过**（`test_decimal.py` 全部 19 个用例真实执行，含新增 `TestDecimalBackends.test_python_and_c_backends`）。
- 相对 attempt 0003（232 tests），本次多出 1 个用例：`TestDecimalBackends.test_python_and_c_backends`（REQ-11/AC-15 单次 discover 双后端覆盖）。

## 真实覆盖率（coverage.py 7.17.5，含 branch）

覆盖范围：`simplejson` 包内 Python 源码，排除 `simplejson/tests/*`（见 `coverage_scope.json`）。C 扩展（`_speedups.c`）无法被 coverage.py 测量，其正确性通过接线检查与 C/纯 Python 两后端一致性核验覆盖。

- **主测试命令**（`unittest discover`）覆盖率：statement 50%（992 语句中 459 未覆盖）——单次 discover 以 C 后端为主，纯 Python 编码器大部分非 Decimal 路径未被触达，故该口径偏低，仅作参考。
- **双后端完整覆盖率**（对 C 后端 + `NoExtensionTestSuite` 纯 Python 后端各执行一遍，共 472 tests）：

```bash
python3 -m coverage run --source=simplejson --branch --omit='simplejson/tests/*' \
  -m simplejson.tests._cibw_runner .
# Ran 472 tests in 3.586s  OK (skipped=72)
```

| 口径 | 数值 | 分子/分母 |
| --- | --- | --- |
| statement | 83.57% | 829 / 992 |
| line | 83.57% | 829 / 992 |
| branch | 86.42% | 420 / 486 |

- 原始报告：`coverage_report.txt`、`coverage.json`、`.coverage`（数据文件）、`htmlcov/index.html`。
- 计划未设定覆盖率阈值；本报告按真实测量口径报告，不编造“达到某阈值”，也未缩小统计 scope（`ordered_dict.py`/`tool.py` 未被 UT 触达，如实计 0%，保留在分母中）。

## 有限 Decimal 精度与尾零（AC-12 / REQ-1）

`use_decimal=True` 时有限 Decimal 走 `str(value)`/`PyObject_Str`，未经 `float()`：

- `Decimal('0.00')` → `'0.00'`（尾零保留，不坍缩为 `'0'`）；
- `Decimal('1234567890.1234567890')` → 完整精度保留（多位有效数字不经 `float()`）；
- `Decimal('1.50')` → `'1.50'`（而非 `'1.5'`）；`1.0`/`10.00`/`100.500`/`1.10`/`2.00`/`1E+2`/`-0.000` 输出均等于 `str(d)`；
- 尾零在 list/dict 值位置与 dict 键位置均保留。

## 三种非有限策略（AC-2/AC-3/AC-4，REQ-2）

`NaN`/`sNaN`/`Infinity`/`-Infinity`（值位置、嵌套值位置、键位置，键位置排除不可哈希的 sNaN）：

- `allow_nan=False`（默认）→ 抛 `ValueError`（含 `not JSON compliant` 语义，AC-8）；
- `ignore_nan=True` → 输出 `null`；
- `allow_nan=True` → `NaN`（sNaN 归入 `NaN`）/`Infinity`/`-Infinity`。

## 普通 float 无漂移（AC-13 / REQ-9）

- `floatstr`（encoder.py）与 `encoder_encode_float`（_speedups.c）均未改动。
- `1.5`→`'1.5'`、`3.1`→`'3.1'`、`-2.5`→`'-2.5'`、`0.0`→`'0.0'`、`1617161771.7650001` 往返一致；`inf`/`-inf`/`nan` 在 `allow_nan=True` 下输出 `Infinity`/`-Infinity`/`NaN`。
- 现有 `test_float.py` 全部通过。

## C 编码器启用与接线核验（AC-10 / REQ-8 / CON-3）

```python
import simplejson, simplejson.encoder, simplejson.scanner
from simplejson._speedups import make_encoder, make_scanner
assert simplejson.encoder.c_make_encoder is make_encoder   # True
assert simplejson.scanner.c_make_scanner is make_scanner   # True
```

- `c_make_encoder is make_encoder`：True；`c_make_scanner is make_scanner`：True；二者均非 None。
- C 编码器默认启用，未以禁用 C 扩展或强制回退纯 Python 作为手段（CON-3 满足）。`_toggle_speedups(False)` 后 `c_make_encoder is None`，`_toggle_speedups(True)` 后恢复。

## C / 纯 Python 后端一致性（AC-6 / AC-11）

独立脚本（`consistency_check.log`）对 118 组场景比较 C 后端与纯 Python 后端结果：

- 有限 Decimal 值/键（48 组，含 `0.00`/尾零/多位有效数字）：两后端均等于 `str(d)`；
- 非有限 Decimal（值位置 48 + 键位置 12，共 60 组）：`allow_nan=False` 抛 `ValueError`、`ignore_nan=True` 输出 `null`、`allow_nan=True` 输出规范 token（sNaN→`NaN`）；
- 普通 float（8 组）：两后端一致；
- `use_decimal=False`（2 组）：两后端均抛 `TypeError`（走 default() 路径，AC-7）。

合计 **118 组比较，0 处不匹配**。注：两后端 `ValueError` 消息的 repr 后缀不同（C 无后缀、纯 Python 带 `Decimal('...')`）——这与既有浮点路径同一不对称一致，AC-8 仅要求“抛 `ValueError` 且语义 `not JSON compliant` 一致”，两后端均满足。

## 结论

unit_test 通过：退出码 0，233 tests OK，真实覆盖率报告已生成并核验（双后端完整 statement/line 83.57%、branch 86.42%），有限 Decimal 精度/尾零保留（`0.00` 与多位有效数字不经 `float()`）、三种非有限策略正确、普通 float 无漂移、C 编码器接线有效且与纯 Python 后端行为一致。
