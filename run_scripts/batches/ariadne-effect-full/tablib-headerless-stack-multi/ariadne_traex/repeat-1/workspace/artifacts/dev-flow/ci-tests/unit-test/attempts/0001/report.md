# unit_test 报告（ci_test / attempt 0001）

node_ref: dev_flow/ci_test
stage: unit_test
status: passed
generated_at: 2026-11-28T15:28:00Z

## 隔离测试依赖安装

command: `test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10" xlrd odfpy openpyxl`
exit_code: 0
test_deps: /tmp/tmp.k0QUawPKGE

（依赖安装到隔离 target 目录，未写入项目依赖清单。pip 提示的 `byted-gmpt-test-cli` 与 `packaging` 版本冲突为宿主环境既有冲突，不影响隔离 target 内 pytest 运行。）

## 单元测试命令、退出码与结果

command: `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack`

exit_code: 0

result:

```
.......                                                                  [100%]
7 passed, 156 deselected in 0.25s
```

## 说明

- 命令与计划 `verification.unit_test_command`、REQ-5 完全一致，`-k stack` 选中 7 个 stack 相关用例并全部通过，无 skipped/xfailed。
- 覆盖率：task/plan 未给出覆盖率阈值，且本任务指定命令不含 coverage 标志、隔离依赖清单无 pytest-cov，故未测量覆盖率，也不编造覆盖率数值。
