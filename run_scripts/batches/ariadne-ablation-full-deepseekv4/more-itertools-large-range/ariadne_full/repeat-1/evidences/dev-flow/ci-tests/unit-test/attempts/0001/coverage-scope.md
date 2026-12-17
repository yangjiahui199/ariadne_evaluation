# 覆盖率口径

- 工具：coverage.py 7.17.5
- 命令：`coverage run --include="more_itertools/*.py" -m unittest discover -s tests`
- scope：`more_itertools/*.py`（业务源码三个模块：__init__.py、more.py、recipes.py）
- 口径：statement（语句）覆盖率；`coverage report --show-missing`
- 阈值：任务未给定覆盖率阈值；项目 Makefile `coverage` 目标默认 `--fail-under=99`。实测 statement 覆盖率 100%，未违反任何配置阈值。
- 分母：2233 statements（排除 88 行，见 coverage.json totals.excluded_lines）

## 实测结果

```
Name                         Stmts   Miss  Cover
------------------------------------------------
more_itertools/__init__.py       3      0   100%
more_itertools/more.py        1806      0   100%
more_itertools/recipes.py      424      0   100%
------------------------------------------------
TOTAL                         2233      0   100%
```

- statement_coverage_percent = 100.0
- covered_lines = 2233, num_statements = 2233, missing_lines = 0
- coverage_passed = true（无阈值可违反，且达到项目默认 99%）
