本轮已为 `simplejson.dumps` 的 Decimal 序列化补上可被 `unittest discover` 发现并运行的回归，覆盖两种编码器、三种非有限策略与有限精度。

## 本轮实际变更

仅 `simplejson/tests/test_decimal.py`：
- 新增 `_assert_raises_both_encoders(exc, obj, **kw)` 辅助方法：先 C 后端、再 `_toggle_speedups(False)` 纯 Python 后端分别断言抛错，`finally` 恢复；无 C 扩展时跳过。
- 新增 `test_decimal_nonfinite_policies_both_encoders`：对 `NaN`/`sNaN`/`Infinity`/`-Infinity` 逐一在**两种后端**下验证三种策略——`allow_nan=True` 输出规范 token、`ignore_nan=True` 输出 `null`、`allow_nan=False` 抛 `ValueError`。
- 在 `test_finite_decimal_precision_both_encoders` 中补充 `Decimal('0.00')` 用例：两种后端均输出 `'0.00'`（保持有限、不转 float），与既有多有效位尾零用例（`1.0`/`10.00`/`1234567890.1234567890`）一起覆盖有限精度。

未跳过旧用例、未放松断言、未改 `_speedups.c`/`encoder.py`/依赖，未禁用 C 编码器。发现矩阵：`test_decimal_encode` + `test_finite_decimal_precision_both_encoders`（有限精度×双后端）、`test_decimal_nonfinite_*`（三策略×C）、`test_decimal_nonfinite_policies_both_encoders`（三策略×双后端）、`test_float_no_drift_both_encoders`（float 无漂移×双后端）。

## 构建与测试

编译（退出码 0，源未变、产物已最新）：
```
python3 setup.py build_ext --inplace
```

正式 UT（退出码 0）：
```
python3 -m unittest discover -s simplejson/tests
```
结果：`Ran 228 tests in 0.502s` → `OK (skipped=30)`。

双后端核对：
- C 后端：`python3 -m unittest simplejson.tests.test_decimal -v` → 14/14 通过。
- 纯 Python 后端（`NoExtensionTestSuite`）→ 14 项 `OK (skipped=3)`（三个「双后端对比」用例在无 C 扩展时按预期跳过，其余全过）。

构建目录 `build/` 与 `.so` 仍被 `.gitignore` 忽略，不会提交。仅做了本地 review 与 UT，未执行模拟编译、部署、功能测试、AB 或 CD。