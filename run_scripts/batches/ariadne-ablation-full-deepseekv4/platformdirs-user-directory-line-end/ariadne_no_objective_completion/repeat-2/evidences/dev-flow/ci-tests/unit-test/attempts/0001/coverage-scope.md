# 覆盖率 scope 与口径（unit_test attempt 0001）

- 测量命令：`PYTHONPATH="src:<test_deps>" python3 -m coverage run --rcfile=/tmp/cov_rcfile --source=src/platformdirs --branch -m pytest -q tests/test_unix.py`（空 rcfile 以规避项目 pyproject.toml 中 `covdefaults` 插件的运行时加载，避免污染本任务的隔离依赖）。
- 源码分母范围：`src/platformdirs`（与 `artifacts/dev-flow/worktree/scope.json` 的 source 业务代码一致；`version.py` 为本地生成的构建期元数据）。
- 测试集合：`tests/test_unix.py`（本阶段 unit_test 的实际本地命令，即任务 REQ-8 的第一条命令）。
- 阈值：任务/计划未给出覆盖率阈值；此处仅报告真实覆盖率，不声称达到任何阈值。项目 `pyproject.toml [tool.coverage] report.fail_under = 76` 适用于完整 tox 套件（全部 tests），不适用于本次任务限定的 `tests/test_unix.py` 范围，因此不作为本阶段门禁。

## 实测结果（coverage.py 7.17.5）

- statement_coverage_percent = 60.76%（1570 条语句，覆盖 954）
- branch_coverage_percent = 51.27%（236 分支，全覆盖 121，部分覆盖 11）
- 本次变更文件 `src/platformdirs/unix.py`：99%（237 语句，1 未覆盖；44 分支，1 部分覆盖）

原始报告：`coverage-report.txt`、机器可读 `coverage.json`。
