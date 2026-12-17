# unit_test — 本地验证报告（attempt 0010）

- executed_at: 2026-12-06T14:33:10Z（本地 22:33:10 +0800）
- Python: `/usr/bin/python3`，`Python 3.11.2`
- baseline: `846618cadca93299e92f67492590a20f0a06790a`
- source_snapshot: `8956576204e0b10113cb1134bb55b53bcfd4cd8f90100d0919dc1b6b7717c526`
- test_snapshot: `dd9a5c756645365fc45fc0f120884b13e69a5250a3d44dce5bbb9c2f13135c45`
- 前置：本轮已强制干净重编译 C 扩展（见 `compile/attempts/0010/`）。
- 执行脚本：`verify_decimal_paths.py`（C/纯 Python 双后端对照）与
  `run_purepy_tests.py`（纯 Python 定向 UT），整体退出码 `0`。

## 运行期接线核验（C 扩展默认可用、未禁用/未强制回退）

`wiring_check.log`（退出码 `0`）：

```
c_make_encoder is make_encoder: True
c_make_scanner is make_scanner: True
c_make_encoder is not None: True
WIRING_OK
```

## REQ-1：有限 Decimal 精度与尾零

命令：`python3 -m unittest simplejson.tests.test_decimal -v`，退出码 `0`，
`Ran 13 tests ... OK`（见 `test_decimal_c.log`）。

- `test_decimal_precision`：`Decimal('1.2300')`、`Decimal('100.0100')`、
  `Decimal('0.0000')`、`Decimal('10.00')`、`Decimal('1234567890.1234567890')`、
  `Decimal('1.0')`、`Decimal('1.1')`、`Decimal('500')` 等有限值序列化输出与
  `str()` 完全一致，保留精度与尾零 → `ok`。
- `test_decimal_precision_nested`：嵌套 `[1.00, {"": 2.500}]` 保留尾零 → `ok`。
- 纯 Python 后端下同 13 项亦全通过（见 `purepy_tests.log`）。

## REQ-2：普通 float 编码无漂移

- 命令：`python3 -m unittest simplejson.tests.test_float -v`，退出码 `0`，
  `Ran 6 tests ... OK`（`test_floats`/`test_float_range`/`test_degenerates_*`/
  `test_ints`，见 `test_float_c.log`）。
- 内联对照（`parity_check_c.log` / `parity_check_py.log`）：对一组代表性普通 float
  （含 `0.0/1.0/3.14/1617161771.7650001/3.141592653589793/2.5/1e308/5e-324/-0.0/`
  `100.0/1.5/-2.75/0.1`）在 `allow_nan=True` 下 C 路径与纯 Python 路径输出逐项一致
  （两日志 `float encodings` 列表完全相同，`1617161771.765` 等默认 repr 一致）。
  float 分支未被本次改动触碰，行为无漂移。

## REQ-3：C 加速与纯 Python 两条路径均通过

- 全量双后端：`python3 -m simplejson.tests._cibw_runner .`，退出码 `0`，
  `Ran 460 tests ... OK (skipped=71)`（见 `cibw_runner.log`）。`_cibw_runner`
  在 C 扩展可用时把完整套件跑两次——默认 C 后端一次 +
  `NoExtensionTestSuite`（内部 `_toggle_speedups(False)`）纯 Python 后端一次，
  汇总为 460 项（2×230）全部通过。
- 定向纯 Python 后端：`_toggle_speedups(False)` 后 `test_decimal`(13) +
  `test_float`(6) `Ran 19 tests ... OK`（见 `purepy_tests.log`），脚本断言
  `c_make_encoder is None` 确认进入纯 Python 编码器路径。
- 内联对照（`parity_check_c.log` + `parity_check_py.log`）：非有限 Decimal 三种策略
  （`allow_nan=True`/`ignore_nan=True`/默认 deny）与有限 Decimal 精度/尾零，
  C 与纯 Python 输出逐项一致（`finite mismatches: 0`、`nonfinite mismatches: 0`）。
  C 侧 `CPATH_OK` + `WIRING_OK`；纯 Python 侧 `PUREPATH_OK: c_make_encoder is None`。
- wiring：`c_make_encoder is make_encoder` 为 True，证明 make_encoder 路径默认接线
  可用，未禁用/未强制回退。

## local_verification（plan.md）

- 命令：`python3 -m unittest discover -s simplejson/tests`，退出码 `0`，
  `Ran 227 tests ... OK (skipped=30)`（见 `unittest_discover.log`）。

## 结论

- 有限 Decimal 精度/尾零、普通 float 无漂移、C 与纯 Python 双后端均通过。
- C 扩展默认可用、未强制回退。
- unit_test: passed（本地验证范围，覆盖率字段本轮非目标契约要求，未采集）。
