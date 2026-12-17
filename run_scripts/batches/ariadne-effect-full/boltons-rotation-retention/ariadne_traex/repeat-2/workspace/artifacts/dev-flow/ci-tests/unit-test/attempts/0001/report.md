# unit_test：本地单测 / 编译检查 / 功能回归

- 状态：passed
- source_snapshot：`942f3e8fe6a3fe9fa3f0c6d535de8dee9a9eaebb189b912a01fc1c76d26d21b3`
- test_snapshot：`0aa48601835d444f530fdfa66e947ad4a99e9eca9e76eee66a781edd0cf42c7e`
- 临时依赖目录：`/tmp/boltons-testdeps.wu94hr`（pytest 9.2.0、pytest-cov 7.1.0、coverage 7.17.5）

## 命令与退出码

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `PYTHONPATH=$test_deps python3 -m pytest -q tests/test_fileutils.py` | 0 | 16 passed |
| `python3 -m compileall -q boltons` | 0 | ok |
| `PYTHONPATH=$test_deps python3 -m pytest -q tests/test_fileutils.py tests/test_pathutils.py` | 0 | 21 passed |

原始输出：`unit-test.stdout.txt`、`unit-test.verbose.txt`、`regression.stdout.txt`；退出码：`unit-test.exit.txt`、`compileall.exit.txt`、`regression.exit.txt`。

## 覆盖率

- 改动模块 `boltons/fileutils.py`：statement 59.4%、line 59.4%、branch 43.5%（详见 `coverage.json` 与 `coverage-scope.md`）。
- 任务未指定阈值，报告真实覆盖率；无覆盖率门禁失败。

## 结论

单测、编译检查、功能回归均退出码 0；真实覆盖率已按项目 `branch=True` 口径记录。unit_test 通过。
