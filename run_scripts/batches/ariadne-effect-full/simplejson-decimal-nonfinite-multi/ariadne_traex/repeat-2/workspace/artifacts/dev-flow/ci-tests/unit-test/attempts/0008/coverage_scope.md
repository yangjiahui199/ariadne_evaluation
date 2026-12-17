# 覆盖率测量口径与 scope（T9 CI unit_test）

- 测量工具：`coverage.py` 7.17.5（`python3 -m coverage`），真实执行，未放宽口径。
- 阈值：任务/计划未给定覆盖率阈值（plan `coverage_policy`：按真实测量口径报告，不编造达标、不放宽口径）。本报告仅记录真实测量值；无阈值时 `coverage_passed=true` 表示覆盖率已按本口径真实测量并记录，不表示达到某个未规定的数值门槛。
- scope：`simplejson` 包的 Python 源码（生产代码），排除 `simplejson/tests`（测试代码不计入被覆盖范围）；C 扩展 `_speedups` 为原生代码，不由 coverage.py 测量（其行为由 `test_decimal.py` 的 C/纯 Python 双后端一致性用例覆盖）。
- 测量命令：
  - `python3 -m coverage run --branch --source=simplejson --omit='simplejson/tests/*' -m unittest discover -s simplejson/tests`（退出码 0，Ran 226 tests OK, skipped=41）
  - `python3 -m coverage report -m`（输出见 `coverage_report.txt`）
  - `python3 -m coverage json -o coverage.json`（机器可读汇总见 `coverage.json`）
- 汇总（来自 `coverage.json` 的 `totals`）：
  - `num_statements` = 992，`covered_lines` = 825 → statement 覆盖率 = 83.17%
  - `num_branches` = 486，`covered_branches` = 415 → branch 覆盖率 = 85.39%
  - `percent_covered`（Cover 列） = 83.90%（display 84%）
- 说明：本 UT 运行在 T9 命令序列的第一步（先 `unittest discover`、后 `build_ext --inplace`），此时工作区尚无 `.so`，故为纯 Python 后端路径（skipped=41 为 C 加速器用例因扩展未构建而跳过）；C 后端路径由后续 `build_ext --inplace` 后的 `python3 -m unittest simplejson.tests.test_decimal` 与测试内 `_toggle_speedups(False)` 双后端一致性用例覆盖。覆盖率测量的是 `simplejson` Python 源码，与后端加载无关。
