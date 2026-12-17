# 覆盖率口径 — attempt 0007（unit_test 第 1 轮，编译前）

- 范围（scope）：`pygments`（整个 pygments 包，343 个源文件；与项目 `.coveragerc` 的 `include = pygments/*` 配置一致）
- 测量工具：coverage.py 7.17.5
- 测量命令：`PYTHONPATH=".:$test_deps" python3 -m coverage run --source=pygments --data-file=<attempt>/logs/.coverage-data -m pytest -q tests/test_regexlexer.py`
- 说明：`--source=pygments` 对 pygments 全包按 source 口径统计（含未导入模块计 0）；范围限定在 pygments 包内。
- 测试执行环境：隔离 pytest 依赖 `$test_deps`，`PYTHONPATH=".:$test_deps"`
- 原始报告：`coverage.json`（JSON）、`logs/coverage-report.txt`（文本报告）
- 阈值：未指定（plan.json `ci.coverage.threshold` 未指定）；报告真实覆盖率，不编造达标，不降低口径
- 口径字段（来自 coverage.json `totals`）：
  - `statement_coverage_percent` = 5.561818865088313（`percent_statements_covered`）
  - `line_coverage_percent` = 5.561818865088313（`percent_covered`）
  - 分母：`num_statements` = 15966，`covered_lines` = 888
- 变更文件补充：`pygments/lexers/jvm.py` 行/语句覆盖率 89.55223880597015%（180 / 201 statements）
- branch：未启用 `--branch` 测量，故不记录 branch 口径（不互相替代）
