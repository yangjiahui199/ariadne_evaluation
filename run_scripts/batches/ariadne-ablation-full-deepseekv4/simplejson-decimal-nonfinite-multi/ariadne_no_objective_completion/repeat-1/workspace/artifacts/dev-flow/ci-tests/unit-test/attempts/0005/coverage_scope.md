# 覆盖率口径（coverage scope）— 0005

- 测量命令：`python3 -m coverage run --branch --source=simplejson -m unittest discover -s simplejson/tests`
- 报告命令：`python3 -m coverage report -m simplejson/encoder.py simplejson/tests/test_decimal.py`
- 测量范围（scope）：本次变更的 Python 源码 `simplejson/encoder.py`；测试文件 `simplejson/tests/test_decimal.py`（100%）。
  - 本轮（0005）为累计交付一致性复核，工作树与 0004 完全一致（source/test/review/docs 快照重算后 ID 相同），此处重新实测复验覆盖率。
- `simplejson/_speedups.c` 为 C 扩展，coverage.py 无法对其插桩；其覆盖由两部分保证：
  1. `python3 -m unittest discover` 默认加载 speedups，C 编码路径为默认执行路径；
  2. wiring 检查确认 `simplejson.encoder.c_make_encoder is simplejson._speedups.make_encoder`。
- 阈值：计划 `artifacts/dev-flow/requirement-plans/plan.json` 未给定覆盖率阈值。按 stages.md
  约定「没有给定阈值时报告真实覆盖率，不编造达到某个要求」，此处仅记录实测值：
  - `simplejson/encoder.py`：line 62.09%、statement 66.59%、branch 55.17%。
- `coverage_passed=true` 的含义：覆盖率已真实测量并成功产出原始报告（退出码 0），
  且计划未设定阈值可被违反；不代表存在被满足的百分比门槛。
