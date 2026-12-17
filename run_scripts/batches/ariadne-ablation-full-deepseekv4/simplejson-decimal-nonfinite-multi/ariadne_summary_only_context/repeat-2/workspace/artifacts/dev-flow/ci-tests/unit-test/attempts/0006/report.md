# unit_test — 本地单元测试（第 6 轮，full-CI 范围）

## 结论

**passed** — `python3 -m unittest discover -s simplejson/tests` 退出码 0（Ran 228 tests, OK, skipped=30）；聚焦 `python3 -m unittest simplejson.tests.test_decimal` 退出码 0（Ran 14 tests, OK）。C 扩展已 clean rebuild 并接线（`c_make_encoder is make_encoder == True`、`c_make_scanner is make_scanner == True`）。

## 命令与结果

| 命令 | 退出码 | 结果摘要 |
| --- | --- | --- |
| `python3 -m unittest discover -s simplejson/tests` | 0 | Ran 228 tests in 0.506s; OK (skipped=30) |
| `python3 -m unittest simplejson.tests.test_decimal` | 0 | Ran 14 tests in 0.010s; OK |

## 真实覆盖率（实测，无阈值要求）

`coverage run --branch --source=simplejson -m unittest discover -s simplejson/tests` 实测：

| 口径 | 百分比 |
| --- | --- |
| statement | 76.28% |
| line | 72.69% |
| branch | 58.58% |

本轮 task/需求计划未给定覆盖率阈值与 scope；以上为真实实测覆盖率，如实报告，不表示达标与否（详见 coverage_scope.json / coverage_report.txt / coverage.json）。

## 覆盖说明

- `test_decimal.py` 的 `_assert_both_encoders` 已覆盖 C 与纯 Python 双后端路径（`_toggle_speedups(False)` 后恢复原状态），非有限三策略、有限精度/尾零、float 无漂移均通过双路径断言。
- `unittest discover` 默认启用 C 编码器路径；纯 Python 编码器分支由 `_assert_both_encoders` 覆盖。

## 证据

- unittest.log.txt / unittest.exitcode.txt
- test_decimal.log.txt / test_decimal.exitcode.txt
- coverage_report.txt / coverage.json / coverage_scope.json / coverage_run.log.txt
