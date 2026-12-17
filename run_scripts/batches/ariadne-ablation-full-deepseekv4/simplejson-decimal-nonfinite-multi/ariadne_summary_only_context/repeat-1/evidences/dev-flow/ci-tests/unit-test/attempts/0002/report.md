# unit_test — 本地验证报告（attempt 0002）

- executed_at: 2026-12-06T11:39:00Z（本地 19:39 CST）
- Python: `/usr/bin/python3`，`Python 3.11.2`
- baseline: `846618cadca93299e92f67492590a20f0a06790a`

## 运行期接线核验

```
simplejson.encoder.c_make_encoder is simplejson._speedups.make_encoder  -> True
simplejson.scanner.c_make_scanner is simplejson._speedups.make_scanner  -> True
```

## REQ-1：有限 Decimal 精度与尾零

命令：`python3 -m unittest simplejson.tests.test_decimal -v`，退出码 0，`Ran 13 tests ... OK`。

覆盖有限精度与尾零（`Decimal('1.2300')`、`Decimal('100.0100')`、`Decimal('0.0000')` 等）的
`test_decimal_precision` 与嵌套 `test_decimal_precision_nested` 均 `ok`（见 `test_decimal_c.log`）。
纯 Python 后端下同 13 项亦全通过（见 `purepy_tests.log`）。

## REQ-2：普通 float 编码无漂移

- 命令：`python3 -m unittest simplejson.tests.test_float -v`，退出码 0，`Ran 6 tests ... OK`
  （`test_floats`/`test_float_range`/`test_degenerates_*`，见 `test_float_c.log`）。
- 内联对照（`parity_check.log`）：对一组代表性普通 float（含 `0.0/1.0/3.14/1617161771.7650001/math.pi`
  及其幂、`1e308/5e-324`）在 `allow_nan=True` 下 C 路径与纯 Python 路径输出逐项一致，
  `float C-vs-PY ... mismatches: 0`。float 分支未被本次改动触碰，行为无漂移。

## REQ-3：C 加速与纯 Python 两条路径均通过

- 全量双后端：`python3 -m simplejson.tests._cibw_runner .`，退出码 0，`Ran 460 tests ... OK (skipped=71)`。
  `all_tests_suite` 会运行完整套件一次（默认 C 后端）+ 一次 `NoExtensionTestSuite`
  （`_toggle_speedups(False)` 纯 Python 后端），460 = 227×2 + 6 doctest，覆盖两后端全量。
- 定向纯 Python 后端：`toggle_speedups(False)` 后 `test_decimal`(13) + `test_float`(6)
  `Ran 19 tests ... OK`（见 `purepy_tests.log`）。
- 内联对照（`parity_check.log`）：非有限 Decimal 三种策略（`allow_nan=True`/`ignore_nan=True`/
  默认 deny）C 与纯 Python 输出逐项一致（`nonfinite ... mismatches: 0`）。

## 结论

- 有限 Decimal 精度/尾零、普通 float 无漂移、C 与纯 Python 双后端均通过。
- C 扩展默认可用、未强制回退。
- unit_test: passed（本地验证范围）。
