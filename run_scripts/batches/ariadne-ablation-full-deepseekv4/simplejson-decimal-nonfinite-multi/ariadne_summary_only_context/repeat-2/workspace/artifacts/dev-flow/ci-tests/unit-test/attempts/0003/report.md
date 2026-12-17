# unit_test — 单元测试执行记录（第 3 轮，当前工作区）

## 结论

**passed** — 主命令退出码 `0`，`Ran 228 tests`，`OK (skipped=30)`。

## 主命令（task 要求）

- 命令文本：`python3 -m unittest discover -s simplejson/tests`
- 退出码：`0`
- 结果摘要：`Ran 228 tests in 0.568s` → `OK (skipped=30)`（30 个 skip 为环境/版本相关的既有跳过项，与本次变更无关）

完整原始输出：`unit-test/attempts/0003/unittest.log.txt`（退出码记录于 `unit-test/attempts/0003/unittest.exitcode.txt`）。

## 验证范围覆盖

- **两种编码器**：主命令默认启用 C 编码器路径；`test_decimal.py` 的 `_assert_both_encoders` 在单次 discover 下经 `json._toggle_speedups(False)`（finally 恢复）显式执行纯 Python 路径。双路径一致性实测见 `dual_path_check.log.txt`（68 组用例 0 mismatch，`DUAL-PATH CONSISTENT`）。
- **三种 non-finite 策略**：`test_decimal_nan_allow`（allow_nan=True）、`test_decimal_nan_ignore`（ignore_nan=True）、`test_decimal_nan_deny`（allow_nan=False 默认拒绝），及键/嵌套变体，均 ok。
- **有限精度 Decimal 序列化**：`test_decimal_precision`（`12345678901234567890.12345678901234567890` 等）、`test_decimal_trailing_zero`（`'1.0'/'10.00'/'0.000'/'1.2300'/'1E+2'`）均 ok，输出等于 `str(d)`。
- **float 无漂移**：`test_float_no_drift` ok。

聚焦测试：`python3 -m unittest simplejson.tests.test_decimal -v` → `Ran 14 tests`，`OK`（原始输出 `test_decimal.log.txt`）。

## 约束核对

- 未跳过旧用例（旧 `test_decimal_*` 全部保留并通过，约束 C7）。
- 未放松断言（新增用例均 `assertEqual` 精确输出 / `assertRaises(ValueError)`，约束 C8）。
- 无真实外部服务（约束 C9）。
- 本轮未执行模拟编译/部署/功能测试/AB/CD（范围外，C6）。

## 环境

- CPython 3.11.2，setuptools 65.0.0
- C 扩展已存在并接线：`simplejson/_speedups.cpython-311-x86_64-linux-gnu.so`，`c_make_encoder is make_encoder == True`、`c_make_scanner is make_scanner == True`
