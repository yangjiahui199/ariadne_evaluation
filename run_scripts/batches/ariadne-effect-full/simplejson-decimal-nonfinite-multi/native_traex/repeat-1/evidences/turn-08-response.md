本轮为复核，未新增功能或改动。逐项按允许范围核对结论如下。

## 复核结果（无缺陷）

**1. `simplejson/encoder.py`（纯 Python 后端）— 一致**
- `decimalstr`：有限值走 `str(o)`（不经 float，保留精度与尾零）；非有限值用 `is_nan()/is_infinite()/is_signed()` 判定——`NaN`/`sNaN` → `NaN`，`Infinity`/`-Infinity` → 规范 token；`ignore_nan` → `null`，`not allow_nan` → `ValueError`。
- 4 处 Decimal 分支（列表元素、字典值、顶层对象、字典键 `_stringify_key`）均已路由到 `_decimalstr`，无遗漏的 `str(value)`。

**2. `simplejson/_speedups.c`（C 后端）— 一致**
- `encoder_encode_decimal`：有限 → `PyObject_Str`（不转 float）；非有限 → 与 float 同策略，复用 `JSON_NaN/JSON_Infinity/JSON_NegInfinity`，`ignore_nan` → `_encoded_const(Py_None)`。
- `decimal_call_bool` 用 `PyObject_CallMethod(..., NULL)`，Py2/Py3 兼容；错误路径返回 -1 并正确传播。
- 字典键（`encoder_stringify_key`）与值（`encoder_listencode_obj`）两处均已接入；引用计数正确（各路径返回新引用，`_steal_accumulate` 接管）。C89-clean、严格 CFLAGS 编译已通过。

**3. `simplejson/tests/test_decimal.py`（回归）— 完整且可发现**
- 旧用例未跳过、断言未放松；新回归覆盖两种编码器（`_check_both_encoders` + `_no_speedups`）、三种非有限策略（allow/ignore/deny）、有限精度（含 `0.00`、尾零、符号、指数、超 float 精度值）。
- `test_float_no_drift` 确认普通/退化 float 无行为漂移。
- `_no_speedups` 精确保存/恢复 `c_make_encoder`，不污染 `NoExtensionTestSuite` 二遍运行。

**4. 说明（`CHANGES.txt`、`index.rst`、`simplejson/__init__.py`、`encoder.py`）— 一致**
- 均写明「有限 Decimal 精度不变、保留尾零」与「非有限值三策略、`sNaN`→`NaN`」，含 `10.00` 兼容例子；`index.rst` 新增 doctest 示例已实际执行通过。

**边界一致性**：`Decimal("-0.00")`、多位有效数字等有限值不转 float；`-NaN` 归并为 `NaN`（与 float 一致）；`sNaN` 不可哈希，键测试正确排除；`use_decimal=False` 仍走 `default()` → `TypeError`。

结论：累计交付一致，无缺陷，本轮不制造新功能或改动。

## UT 结果

编译：
```
python3 setup.py build_ext --inplace   # 已是最新；_speedups.so 仍存在
```

主命令：
```
python3 -m unittest discover -s simplejson/tests
```
结果：
```
Ran 225 tests in 0.595s
OK (skipped=30)
退出码: 0
```

补充验证（C + 纯 Python 双后端 + doctest，`_cibw_runner`）：
```
Ran 456 tests in 1.277s
OK (skipped=71)
退出码: 0
```

未执行模拟编译、部署、功能测试、AB 或 CD。