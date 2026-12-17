# unit_test 本地验证报告（attempt 0014）

本轮按 task 要求先完成本地验证（含 C 扩展重编译）：

1. `python3 setup.py build_ext --inplace` → 退出码 0（C 扩展由当前 `_speedups.c` 重新编译，证据见 `compile/attempts/0011/`）
2. `python3 -m unittest discover -s simplejson/tests` → `Ran 227 tests in 0.559s`，`OK (skipped=30)`，退出码 0
3. `python3 -m unittest simplejson.tests.test_decimal -v` → `Ran 13 tests`，`OK`，退出码 0

- 227 项全量通过，skipped=30 全部来自既有环境门槛（与本次变更无关）。
- `test_decimal` 13 项全部通过，`_both_encoders` 使 `unittest discover` 单进程内覆盖默认 C 编码器与纯 Python 编码器两条路径。
- wiring 检查确认 C 扩展默认可用：`c_make_encoder is make_encoder`、`c_make_scanner is make_scanner` 均为 True。
- 覆盖三种 non-finite 策略（allow_nan=True / 默认 deny / ignore_nan=True）、sNaN、有限精度与尾零、嵌套值与非有限键。
- 未跳过旧用例、未放松既有断言、未依赖真实外部服务。
- 覆盖率字段（coverage_report_ref/coverage_scope_ref/coverage_passed）不属于本轮目标契约要求，未采集。
