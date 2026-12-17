本轮完成。实现层面（有限 Decimal 走 `str()` 保留精度、float 路径未动）已在前两轮就位；本轮补齐「相关说明」并把「分别验证两种编码器」的测试落实。

## 实际变更

**`simplejson/encoder.py`**（说明）
- `use_decimal` 文档补充一句：有限 `Decimal` 以 `str(value)` 序列化，保留完整精度与尾零；非有限值遵循 `allow_nan`/`ignore_nan` 策略。接口未变。

**`simplejson/tests/test_decimal.py`**（验证两种编码器）
- 新增 `_check_both_encoders(obj, expect, **kw)` 与 `_check_raises_both_encoders(...)`：先走默认路径（加载 C 扩展时即 C 编码器），再经 `_no_speedups()` 强制纯 Python 路径各断言一次；`_no_speedups` 保存并精确恢复 `c_make_encoder`，不污染 `NoExtensionTestSuite` 的纯 Python 遍。
- `test_finite_decimal_precision`：覆盖尾零/符号/指数（`10.00`、`1.10`、`0.000`、`-0.00`、`1E+2`、`1234567890.1234567890`），两后端均等于 `str(value)`。
- `test_float_no_drift`：普通 float 两后端均等于 `repr(value)`（`1.5`、`1.0`、`-0.0`、`1617161771.7650001`、`3.141592653589793`）；退化 float（`inf`/`-inf`/`nan`）两后端仍遵循既有 `allow_nan`/`ignore_nan` 策略。
- 既有非有限 Decimal 测试（allow/ignore/deny）改为通过上述 helper 显式覆盖两种编码器。

## 本地 review 结论
- 有限 Decimal 精度与尾零在 C（`PyObject_Str`）与纯 Python（`str`）两条路径语义一致，测试逐项锁定。
- float 处理代码零改动，`test_float_no_drift` 直接断言 `repr` 一致 + 退化值策略不变，确认无漂移。
- `_no_speedups` 恢复逻辑正确：`saved is not None` 才 `_toggle_speedups(True)`，双遍运行（`_cibw_runner`）通过，未误开/误关加速。
- 未改依赖、未禁用 C 编码器（`c_make_encoder` 仍可用）；构建产物仍被 `.gitignore` 忽略，不提交。

## UT 结果

编译：
```
python3 setup.py build_ext --inplace   # 已是最新，未重编；_speedups.so 仍存在
```

主命令：
```
python3 -m unittest discover -s simplejson/tests
```
结果：
```
Ran 225 tests in 0.601s
OK (skipped=30)
退出码: 0
```

补充验证（C + 纯 Python 双后端，`_cibw_runner`）：
```
Ran 456 tests in 1.189s
OK (skipped=71)
退出码: 0
```

未执行模拟编译、部署、功能测试、AB 或 CD。