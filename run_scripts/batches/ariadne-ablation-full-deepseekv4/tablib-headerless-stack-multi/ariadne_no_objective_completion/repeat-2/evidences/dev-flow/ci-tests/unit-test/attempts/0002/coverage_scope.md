# coverage_scope / 覆盖率口径

- 测量命令：`PYTHONPATH="src:$test_deps" python3 -m coverage run --source=tablib --branch -m pytest -o addopts= -q tests/test_tablib.py -k stack`
- 报告命令：`python3 -m coverage report -m`（term 输出，见 coverage_report.txt）；`python3 -m coverage json`（机器可读，见 coverage.json）
- 测量范围（scope）：`--source=tablib`，即 `src/tablib` 包（业务源码根，对应 plan.project.source_root `src/tablib`）。
- 度量口径：statement（`percent_statements_covered`）与 branch（`percent_branches_covered`），来自 coverage.py 7.18.0 的 `coverage json` totals。
  - statement_coverage_percent = 15.01（304/2025）
  - branch_coverage_percent = 8.10（51/630）
- 阈值：本任务未设置覆盖率阈值（plan.build_test.coverage.required=false）。pytest.ini 默认 `--cov` 由 `-o addopts=` 关闭；覆盖率仅为可核验的真实测量，不作达标判定。
- 排除项：沿用项目 `.coveragerc` 的 `exclude_lines`（`pragma: no cover` 与 `if __name__ == .__main__:.`）。
