# 覆盖率口径（coverage scope）

- 主 UT 命令：`python3 -m unittest discover -s simplejson/tests`（C 扩展已加载，覆盖 C 后端路径）。
- 双路径补充命令：`python3 -m simplejson.tests._cibw_runner .`（先跑 C 加速路径，再经 `NoExtensionTestSuite` + `_toggle_speedups(False)` 跑纯 Python 路径）。
- 覆盖率测量命令（双路径，覆盖纯 Python `encoder.py` 的 `decimalstr` 闭包与 `_make_iterencode` 分支）：
  - `python3 -m coverage run --branch --source=simplejson -m simplejson.tests._cibw_runner .`
  - `python3 -m coverage report -m simplejson/encoder.py simplejson/tests/test_decimal.py`
  - `python3 -m coverage json -o coverage.json`
- 测量范围（scope）：本次变更的 Python 源码 `simplejson/encoder.py`；测试文件 `simplejson/tests/test_decimal.py`。
- `simplejson/_speedups.c` 为 C 扩展，coverage.py 无法对其插桩；其覆盖由两部分保证：
  1. `python3 -m unittest discover` 默认加载 speedups，C 编码路径为默认执行路径；
  2. wiring 检查确认 `simplejson.encoder.c_make_encoder is simplejson._speedups.make_encoder`。
- 阈值：计划 `artifacts/dev-flow/requirement-plans/plan.json` 未给定覆盖率阈值。按 stages.md 约定「没有给定阈值时报告真实覆盖率，不编造达到某个要求」，此处仅记录实测值。
- 实测值（`simplejson/encoder.py`，双路径）：
  - statement 94.84%（`percent_statements_covered` = covered_lines 423 / num_statements 446）
  - line 93.34%（`percent_covered` = (423 + 264) / (446 + 290)）
  - branch 91.03%（`percent_branches_covered` = 264 / 290）
- `simplejson/tests/test_decimal.py`：line/statement/branch 均 100%（74/74，22/22）。
- `coverage_passed=true` 的含义：覆盖率已真实测量并成功产出原始报告（退出码 0），且计划未设定阈值可被违反；不代表存在被满足的百分比门槛。
