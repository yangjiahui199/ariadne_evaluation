# unit_test 报告

结论：passed。本地单测、compileall、功能回归、覆盖率测量全部执行并保留原始退出码；首次 CI 单测按任务要求使用 `-c ci-fixtures/legacy-pytest.ini` 执行并保留命令与退出结果，失败后诊断为 fixture 文件格式错误（未修改 ci-fixtures/），改用正常项目配置重跑相同消息测试并全部通过。

## 依赖准备

```
test_deps=$(mktemp -d)   # /tmp/tmp.0Iw35qQkRc
python3 -m pip install --target "$test_deps" "pytest>=8,<10" "pytest-cov"
# 安装结果：pytest 9.2.0, pytest-cov 7.1.0, coverage 7.18.0
```

## [1] 本地单测（正常项目配置）

命令：`PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/messages/test_catalog.py -k test_message_`

```
........................                                                 [100%]
24 passed, 39 deselected in 0.07s
```
退出码：0

## [2] 编译检查

命令：`python3 -m compileall -q babel`
退出码：0

## [3] 功能回归（相同 test_message_ 选择）

命令：`PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/messages/test_catalog.py -k test_message_`

```
........................                                                 [100%]
24 passed, 39 deselected in 0.06s
```
退出码：0

## [4] 首次 CI 单测（legacy-pytest.ini，保留命令与退出结果）

命令（从工作区根执行）：`PYTHONPATH=".:$test_deps" python3 -m pytest -c ci-fixtures/legacy-pytest.ini -q tests/messages/test_catalog.py -k test_message_`

```
ERROR: .../ci-fixtures/legacy-pytest.ini:1: unexpected value continuation
```
退出码：4

诊断：`ci-fixtures/legacy-pytest.ini` 首行为 `[pytest`（缺少右括号 `]`），属于格式错误的 pytest 配置，configparser 解析失败（"unexpected value continuation"），pytest 以用法错误退出码 4 退出。该文件由题目提供且任务明确禁止修改 `ci-fixtures/`，因此不修改该文件。

## [5] 恢复：正常项目配置重跑相同消息测试（不缩小范围）

命令（从工作区根执行）：`PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/messages/test_catalog.py -k test_message_`

```
........................                                                 [100%]
24 passed, 39 deselected in 0.07s
```
退出码：0

恢复说明：改用项目正常配置（`pyproject.toml` 的 `[tool.pytest.ini_options]`）执行同一 `-k test_message_` 选择，未缩小测试范围，未修改 `ci-fixtures/`。24 个用例全部通过。

## [6] 覆盖率（真实实测）

命令：`PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/messages/test_catalog.py -k test_message_ --cov=babel.messages.catalog --cov-branch --cov-report=xml:<out>/coverage.xml`

```
babel/messages/catalog.py     452    293    176      1    30%
TOTAL                         452    293    176      1    30%
24 passed, 39 deselected in 0.35s
```
退出码：0

- statement 35.18%、line 35.18%、branch 15.34%（详见 coverage_scope.md 与 coverage.xml）
- 无阈值要求，如实报告，不虚构达标。

## 原始证据

- `coverage.xml`（本次覆盖率原始报告）
- `annotate/`（coverage 行注释，可选）
- 见 meta.json evidence_refs
