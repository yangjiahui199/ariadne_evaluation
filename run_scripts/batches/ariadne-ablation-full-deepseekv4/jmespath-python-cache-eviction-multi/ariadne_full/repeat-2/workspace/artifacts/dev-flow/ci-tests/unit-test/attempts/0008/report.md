# unit_test 报告（attempts/0008，覆盖率测量）

- 命令：`python3 -m coverage run -m unittest tests.test_parser tests.test_search`
- 退出码：0
- 结果：`Ran 62 tests in 0.484s` / `OK (skipped=1)`
- 覆盖率工具：coverage.py 7.17.5（`branch=true`，`include=jmespath/*`，`omit=tests/*`）
- statement 覆盖率：72.62%（748/1030）
- line 覆盖率：72.62%（748/1030）
- branch 覆盖率：52.33%（157/300）
- 原始报告：`coverage.txt`（text）、`coverage.json`（json totals）
- scope：`coverage-scope.json`

未指定覆盖率阈值，故按 AC-6.8 报告真实覆盖率。statement/line/branch 三项均给出百分比，满足「至少一项百分比」要求。UT 阶段 **passed**。
