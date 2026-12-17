# 覆盖率 scope（unit-test attempts/0002）

本次 TODO-5 本地验证的覆盖率口径：

- 变更的 Python 源码为 `simplejson/encoder.py`；`simplejson/_speedups.c` 是 C 扩展，coverage.py 无法插桩，由 `python3 -m unittest discover -s simplejson/tests`（默认加载 C 加速路径）与 wiring 检查覆盖。
- 命令：`python3 -m coverage run --branch --source=simplejson -m simplejson.tests._cibw_runner .`（覆盖 C 加速与纯 Python 双路径）。
- 变更文件报告：`python3 -m coverage report -m simplejson/encoder.py simplejson/tests/test_decimal.py`

实测结果（2026-12-06，Python 3.11.2，coverage.py 7.17.5）：

| 范围 | Stmts | Miss | Branch | BrPart | Cover |
| --- | --- | --- | --- | --- | --- |
| simplejson/encoder.py | 446 | 23 | 290 | 14 | 93% |
| simplejson/tests/test_decimal.py | 96 | 0 | 28 | 0 | 100% |
| 两文件合计 | 542 | 23 | 318 | 14 | 94% |

全量 `--source=simplejson`（含未变更模块）coverage.json totals：
- statement（percent_covered）：86.03%
- branch（percent_branches_covered）：84.65%

计划未给定覆盖率阈值，仅报告真实覆盖率；本轮不判定“达标”，仅记录实测口径。
