# 覆盖率口径与 scope

- 测量命令：`python3 -m pytest -q tests/test_time.py --cov=humanize.time --cov-report=term-missing --cov-report=json`
- 工具：pytest 9.2.0 + pytest-cov + coverage（安装到同一临时 test_deps 目录，不修改项目构建/依赖定义）
- scope：`src/humanize/time.py`（本次唯一生产改动文件）
- 口径：coverage.py 默认（statement/line 覆盖）；branch 未启用（num_branches=null），不编造分支覆盖。
- 结果：line_coverage_percent=100.0、statement_coverage_percent=100.0（286/286 statements，0 missing）。
- 阈值：任务/计划未给定覆盖率阈值，故 coverage_passed 仅表示真实测量完成且无门禁阈值可失败；报告真实数字，不声称达到某个外部目标。
