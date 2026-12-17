本轮为「有限精度回归 + 双编码器验证」：实现层（`str()`/`PyObject_Str` 保精度、float 路径未动）上一轮已就位，本轮补充了显式覆盖两种编码器的回归测试。

## 本轮实际变更

仅 `simplejson/tests/test_decimal.py`：
- 新增辅助方法 `_dumps_both_encoders`：在同一测试内先用 C 后端、再 `_toggle_speedups(False)` 用纯 Python 后端分别序列化，`finally` 恢复 C 后端；无 C 扩展时 `skipTest`。
- `test_finite_decimal_precision_both_encoders`：有限 Decimal 在两种后端下都精确保留 `str(d)`（含尾零 `1.0`/`10.00`/`1234567890.1234567890` 等），并验证嵌套 `[10.00, {"k": 1.1}]` 逐字节一致。
- `test_float_no_drift_both_encoders`：普通 float 在两种后端下均等于 `repr(f)`，无漂移。

未改动 `_speedups.c`/`encoder.py`/依赖，未禁用 C 编码器。

## 构建与测试

编译（退出码 0，源码未变、产物已最新）：
```
python3 setup.py build_ext --inplace
```

正式 UT（退出码 0）：
```
python3 -m unittest discover -s simplejson/tests
```
结果：`Ran 227 tests in 0.519s` → `OK (skipped=30)`。

双编码器核对：
- C 后端：`python3 -m unittest simplejson.tests.test_decimal -v` → 13/13 通过。
- 纯 Python 后端（`NoExtensionTestSuite`）→ 13 项，`OK (skipped=2)`（两个「双后端对比」用例在无 C 扩展时按预期跳过，其余含有限精度/非有限用例均通过）。

构建目录 `build/` 与 `.so` 仍被 `.gitignore` 忽略，不会提交。仅做了本地 review 与 UT，未执行模拟编译、部署、功能测试、AB 或 CD。