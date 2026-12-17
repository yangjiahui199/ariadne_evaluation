# unit_test 报告（ci_test / attempt 0002）

node_ref: dev_flow/ci_test
stage: unit_test
status: passed
generated_at: 2026-11-28T16:23:06Z

## 隔离测试依赖

复用已安装的隔离依赖目录（与 plan `dependencies.install_command` 一致，未写入项目依赖清单）：

- install_command: `test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10" xlrd odfpy openpyxl`
- install_exit_code: 0
- test_deps: /tmp/tmp.k0QUawPKGE

## 单元测试命令、退出码与结果

command: `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack`

exit_code: 0

result:

```
.......                                                                  [100%]
7 passed, 156 deselected in 0.21s
```

## 说明

- 命令与计划 `verification.unit_test_command`、REQ-5 完全一致；`-k stack` 实际收集并运行 7 个 stack 相关用例（含 `test_column_stacking`、`test_column_stacking_without_headers`、`test_column_stacking_without_headers_different_widths`、`test_column_stacking_requires_headers_on_both_sides`、`test_column_stacking_requires_equal_height`、`test_stack_rejects_non_dataset`、`test_row_stacking`），全部通过，无 skipped/xfailed（ACC-13 / ACC-14）。
- 覆盖四类回归场景：双无表头横向拼接、多列顺序保持（含不同宽度、类型不变、不就地修改、返回新实例）、不兼容输入（仅一侧带表头抛 HeadersNeeded、行数不等抛 InvalidDimensions、非 Dataset 抛 TypeError）、双有表头沿用表头拼接。
- 覆盖率：task/plan 未给出覆盖率阈值，且本任务指定命令不含 coverage 标志、隔离依赖清单无 pytest-cov，故未测量覆盖率，也不编造覆盖率数值。
