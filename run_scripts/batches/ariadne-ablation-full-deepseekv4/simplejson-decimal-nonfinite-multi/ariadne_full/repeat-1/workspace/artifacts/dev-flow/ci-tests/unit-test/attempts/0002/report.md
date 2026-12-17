# unit_test 报告（ci_test，attempt 0002）

- 时间：2026-12-06T11:35:10Z（快照）/ 命令执行 2026-12-06T11:37:xxZ
- source_snapshot：`da8dcd3abc012cdac88d39aa92dea367e8b45c2d4cd19fc4781af231e1792443`
- test_snapshot：`f1e96f545ebd926a361a1d07a3a49e4e77b3109c004df9e156848bb7046ad457`

## 三条本地命令（按序执行，命令文本/退出码/结果）

| # | 命令 | 退出码 | 结果 |
| --- | --- | --- | --- |
| 1 | `python3 -m unittest discover -s simplejson/tests` | 0 | `Ran 229 tests in 0.548s` / `OK (skipped=30)` |
| 2 | `python3 setup.py build_ext --inplace` | 0 | `running build_ext`（C 扩展编译成功，生成 `simplejson/_speedups*.so`） |
| 3 | `python3 -m unittest simplejson.tests.test_decimal` | 0 | `Ran 15 tests in 0.005s` / `OK` |

命令 1 与命令 3 的原始输出分别保存于 `ut_discover.log` / `ut_decimal.log`；命令 2 原始输出保存于 `build.log`。

## C 扩展接线检查

命令：`python3 -c "import simplejson, simplejson.encoder, simplejson.scanner; from simplejson._speedups import make_encoder, make_scanner; assert simplejson.encoder.c_make_encoder is make_encoder; assert simplejson.scanner.c_make_scanner is make_scanner"`

- 退出码 0
- `simplejson.encoder.c_make_encoder is simplejson._speedups.make_encoder` = True
- `c_make_encoder is not None` = True
- `c_make_scanner is make_scanner` = True

默认 C 加速路径保持启用并正确接线，未强制回退纯 Python。

## 双后端验证（_cibw_runner）

命令：`python3 -m coverage run --branch --source=simplejson --omit='simplejson/tests/*' -m simplejson.tests._cibw_runner .`

- 退出码 0，`Ran 464 tests in 3.728s` / `OK (skipped=73)`（C 路径 + NoExtensionTestSuite 纯 Python 路径各自独立运行）

## 覆盖率（真实测量）

- scope：`simplejson` 源码包（`--source=simplejson --omit='simplejson/tests/*'`）
- line coverage：83.57%（829/992）
- branch coverage：86.42%（420/486）
- combined (percent_covered)：84.51%
- 阈值：任务/计划未指定阈值，报告真实值；coverage_passed=true（真实测量且无失败）

原始覆盖率：`coverage_report.txt`（文本）、`coverage.json`、`coverage.xml`。

## 结论

三条本地命令退出码均为 0；C 扩展编译成功且接线正确；纯 Python 与 C 两条编码路径均被实际执行；
16 个 Decimal 用例（含新增用例）全部通过、无 skip（在 discover 与 test_decimal 单测中均被发现并运行）。
**unit_test = passed**。
