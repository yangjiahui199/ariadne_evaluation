# 覆盖率口径（unit_test attempt 0004）

- 命令: `PYTHONPATH="src:$test_deps" python3 -m coverage run --source=tablib --branch -m pytest -o addopts= -q tests/test_tablib.py -k stack`（exit_code=0，10 passed, 156 deselected）
- 覆盖率工具: coverage 7.17.5（系统 Python 3.11.2，测试依赖为隔离 mktemp 目录 /tmp/tmp.IPUH1k3654）
- 计划未指定覆盖率阈值；本报告记录真实覆盖率，不人为调高口径。

## 范围说明

- 源码快照 scope 为 `src`（全量 src/tablib），隔离命令仅运行 `-k stack`（10/166 测试），因此全包覆盖率较低属预期。
- 本 task 变更集中在 `src/tablib/core.py` 的 `Dataset.stack_cols`（769-819 行）。该方法的语句与分支在 `-k stack` 下被完全覆盖（missing_lines 未包含 769-819 区间）。

## 实测覆盖率

| 范围 | statement | line | branch |
| --- | --- | --- | --- |
| src/tablib/core.py | 44.22% (195/441) | 39.19% | 26.44% (46/174) |
| src/tablib（全包） | 15.16% (307/2025) | 13.60% | 8.57% (54/630) |

- stack_cols 方法（变更点）：语句/分支覆盖 100%（missing_lines 无 769-819 区间）。
- 原始报告: `artifacts/dev-flow/ci-tests/unit-test/attempts/0004/coverage.txt`、`coverage.json`。
