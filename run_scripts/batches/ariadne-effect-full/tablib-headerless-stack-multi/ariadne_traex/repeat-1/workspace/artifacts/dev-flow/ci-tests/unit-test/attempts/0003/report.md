# unit_test 报告（ci_test / attempt 0003）

node_ref: dev_flow/ci_test
stage: unit_test
status: passed
generated_at: 2026-11-28T17:27:30Z

## 结论

完整 CI 的 unit_test 阶段通过。隔离测试依赖按计划安装成功（退出码 0）；三条本地命令依次执行并均退出码 0；真实覆盖率已测量（无阈值要求，不编造达标结论）。

## 隔离依赖安装

- 命令：`test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10" xlrd odfpy openpyxl`
- test_deps 目录：`/tmp/tmp.M9A9jhRExe`
- 退出码：0
- 结果：`Successfully installed ... pytest-9.2.0 xlrd-2.0.2 odfpy-1.4.1 openpyxl-3.1.5 ...`
- 依赖写入隔离 target 目录，未修改 `pyproject.toml` / `tox.ini` / `tests/requirements.txt` 等项目依赖清单（REQ-21 / ACC-21）。
- 原始输出：`pip_install.log`（注：日志中 `byted-gmpt-test-cli` 的 resolver 警告来自系统环境，不影响隔离 target 目录，退出码仍为 0）。

## 三条本地命令

| 序 | 命令 | 退出码 | 结果 |
| --- | --- | --- | --- |
| 1 | `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack` | 0 | `7 passed, 156 deselected in 0.21s` |
| 2 | `python3 -m compileall -q src/tablib` | 0 | 无输出（quiet 模式） |
| 3 | `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack` | 0 | `7 passed, 156 deselected in 0.21s` |

三条命令的命令文本、退出码与输出已分别保存至 `cmd1_pytest_stack_1.log`、`cmd2_compileall.log`、`cmd3_pytest_stack_2.log`（REQ-5 / ACC-5：compile 本地命令与两次 pytest 均执行且保存证据）。

## 覆盖率

- 无覆盖率阈值要求（任务/计划未给定阈值；计划 `verification` 无 coverage 阈值项）。
- 按 stages.md「没有给定阈值时报告真实覆盖率，不编造达标」的要求，使用系统 `coverage` 模块对 `-k stack` 选择实测：
  - 命令：`PYTHONPATH="src:$test_deps" COVERAGE_FILE=… python3 -m coverage run --source=src/tablib -m pytest -o addopts= -q tests/test_tablib.py -k stack`（退出码 0）
  - line coverage：**16%**（TOTAL 2025 stmts / 1710 missed；`src/tablib/core.py` 为 46%）
- 覆盖率原始报告：`coverage_report.txt`。

## 快照

- source_snapshot: `b4f1897e46898c82415d889c14504fd9bfae052950000552b47ef45eb7ef28c3`（2026-11-28T17:26:05Z）
- test_snapshot: `8825f2608d36c4b0e2b102f10177056eeebd486e0e47879bf4f899fe278e33f5`（2026-11-28T17:26:05Z）
