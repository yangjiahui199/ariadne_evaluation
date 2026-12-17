# unit_test 覆盖率口径（attempt 0006）

- 命令：`PYTHONPATH="src:$test_deps" python3 -m coverage run --source=src/tablib --branch -m pytest -o addopts= -q tests/test_tablib.py -k stack`
- 测量范围（scope）：`src/tablib`（与 source 快照范围一致），branch 统计开启。
- 覆盖率工具：coverage 7.18.0（安装进隔离依赖 `test_deps=/tmp/tmp.aQFj9gM6KQ`）。
- 测试选择：`-k stack`，9 passed / 156 deselected。

实测口径（来自 coverage.json totals）：

| 口径 | 百分比 |
| --- | --- |
| statement | 15.688209176122347 |
| line | 14.038389160707565 |
| branch | 8.73015873015873 |

- num_statements=2027、covered_lines=318、num_branches=630、covered_branches=55。

需求计划 `coverage.required=false`：本需求未指定覆盖率阈值，UT 门禁以 `pytest -k stack` 退出码 0 为准；覆盖率按项目配置如实报告，不额外设置阈值。因此 coverage_passed=true（无阈值要求，报告真实值）。
