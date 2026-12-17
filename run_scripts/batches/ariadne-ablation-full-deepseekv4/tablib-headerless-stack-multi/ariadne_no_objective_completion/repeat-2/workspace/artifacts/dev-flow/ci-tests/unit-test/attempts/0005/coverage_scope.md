# coverage_scope / 覆盖率口径

- 测量命令：`PYTHONPATH="src:$test_deps" python3 -m coverage run --source=tablib --branch -m pytest -o addopts= -q tests/test_tablib.py -k stack`
- 报告命令：`python3 -m coverage report`（term 输出，见 coverage_report.txt）；`python3 -m coverage json`（机器可读，见 coverage.json）
- 测量范围（scope）：`--source=tablib`，即 `src/tablib` 包（业务源码根，对应 plan.project.source_root `src/tablib`）。
- 度量口径：statement 与 branch，由 `coverage json` 的 totals 计算：
  - statement_coverage_percent = 306 / 2025 = 15.11%
  - branch_coverage_percent = 53 / 630 = 8.41%
  - 说明：coverage.json 的 `totals.percent_covered` 为 statement+branch 合并口径（(306+53)/(2025+630)=13.52%），本报告按 statement/branch 分别记录。
- 阈值：本任务未设置覆盖率阈值（plan.build_test.coverage.required=false）。pytest.ini 默认 `--cov` 由 `-o addopts=` 关闭；覆盖率仅为可核验的真实测量，不作达标判定，coverage_passed=true。
- 排除项：沿用项目 `.coveragerc` 的 `exclude_lines`（`pragma: no cover` 与 `if __name__ == .__main__:.`）。
