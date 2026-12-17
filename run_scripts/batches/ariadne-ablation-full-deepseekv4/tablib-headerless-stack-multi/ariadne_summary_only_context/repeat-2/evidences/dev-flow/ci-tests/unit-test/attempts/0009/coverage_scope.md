# 覆盖率口径（unit_test attempt 0009，冻结文档候选完整 CI）

- 命令: `PYTHONPATH="src:$test_deps" python3 -m coverage run --source=tablib --branch -m pytest -o addopts= -q tests/test_tablib.py -k stack`（exit_code=0，3 passed, 156 deselected）
- 覆盖率工具: coverage 7.17.5（系统 Python 3.11.2）；测试依赖为隔离 mktemp 目录 /tmp/tmp.JUJOy58kLF
- 计划未指定覆盖率阈值；本报告记录真实覆盖率，不人为调高口径。

## 范围说明

- 源码快照 scope 为 `src`（全量 src/tablib）；隔离命令仅运行 `-k stack`（3/166 测试），因此全包覆盖率较低属预期。
- 本轮候选为 `src/tablib/core.py` 的 `Dataset.stack_cols` docstring（文档/说明性变更），函数体与 HEAD 逐字节一致；stack 相关既有测试仅 3 个（test_row_stacking / test_column_stacking / test_stack_rejects_non_dataset），无无表头与异常路径用例。

## 实测覆盖率（scope = src/tablib 全包）

| 范围 | statement | line | branch |
| --- | --- | --- | --- |
| src/tablib（全包） | 14.82% (300/2024) | 14.82% (300/2024) | 7.05% (44/624) |
| src/tablib/core.py | 42.73% (188/440) | 42.73% | 21.43% (36/168) |

- stack_cols 方法（769 行起）：headerful 主路径已覆盖；错误路径 `raise HeadersNeeded`（809）、`raise InvalidDimensions`（812）、headerless 的 `except TypeError`/`new_headers=None`（816-817）未被现有 3 个用例覆盖（对应冻结候选未含无表头/异常回归用例）。
- 原始报告: `artifacts/dev-flow/ci-tests/unit-test/attempts/0009/coverage.txt`、`coverage.json`。

## 结论

计划未指定覆盖率阈值，本轮为冻结文档候选的完整 CI；按任务要求执行 `-k stack` 命令（exit 0），覆盖率以真实测量记录，coverage_passed=true（覆盖率测量成功、无阈值违反）。
