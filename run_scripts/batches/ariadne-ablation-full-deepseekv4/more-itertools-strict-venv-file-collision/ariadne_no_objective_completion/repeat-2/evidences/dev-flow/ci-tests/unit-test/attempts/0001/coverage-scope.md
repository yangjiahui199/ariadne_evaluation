# 覆盖率口径（coverage scope）

## 测量范围
- source：`more_itertools`（`--source=more_itertools`，含 `more.py`、`recipes.py`、`__init__.py`）
- 命令：`PYTHONPATH=/root/.local/lib/python3.11/site-packages .venv-strict/bin/python -m coverage run --source=more_itertools --branch -m unittest discover -s tests`
- 报告命令：`... -m coverage report` / `... -m coverage json`

## 口径说明
- statement coverage：`percent_statements_covered`（99.69%）
- line coverage：`percent_covered`（99.31%）
- branch coverage：`percent_branches_covered`（98.37%）

## 阈值
- 本任务/计划未定义覆盖率阈值。仅报告真实测量值；`coverage_passed=true` 仅表示真实覆盖率测量成功完成（无阈值可失败），未声称达到任何未定义阈值。

## 测量工具说明
- `coverage.py` 7.17.5 位于系统 user site-packages（`/root/.local/lib/python3.11/site-packages`），该目录仅含 coverage 包。
- 通过 `PYTHONPATH` 将覆盖率测量工具暴露给 venv 的 Python（`--without-pip` 的 venv 未安装 pip/coverage），属只读使用；未向系统 Python 安装/卸载任何包，未修改系统 Python。
