# 覆盖率口径（coverage scope）

- 测量工具：coverage.py 7.18.0（隔离依赖目录 `$test_deps` 内安装，另见 `commands.sh`）。
- 测试命令：`PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack`（与任务要求一致，未修改）。
- 覆盖率命令：`python3 -m coverage run --source=src/tablib --branch -m pytest -o addopts= -q tests/test_tablib.py -k stack`。
- 统计范围：`src/tablib`（即 `tablib` 业务包），与项目 `pytest.ini` 中 `--cov=tablib` 的业务源码口径一致。任务未指定额外阈值（需求计划 `coverage.required=false`），故如实报告，不设置阈值。
- 说明：项目 `pytest.ini` 的 addopts 还包含 `--cov=tests`（测量测试代码自身），本阶段按单元测试门禁口径只统计业务源码 `src/tablib`，不统计测试文件自身。
- 三口径数值（来自 `coverage.json` 的 `totals`，`--branch` 开启）：
  - statement（语句）：`percent_statements_covered`
  - line（行）：`percent_covered`
  - branch（分支）：`percent_branches_covered`
- 被排除行：`excluded_lines=32`（`.coveragerc` 的 `pragma: no cover` / `__main__` 守卫，不参与行覆盖率分母计算口径，数值见 `coverage.json`）。
