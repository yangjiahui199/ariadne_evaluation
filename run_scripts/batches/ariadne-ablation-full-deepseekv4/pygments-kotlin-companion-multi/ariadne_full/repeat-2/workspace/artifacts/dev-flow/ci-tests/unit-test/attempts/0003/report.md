# unit_test 尝试 0003（turn 9 完整 CI 第一次 UT，compileall 前）

- 状态：passed
- 计划：artifacts/dev-flow/requirement-plans/plan.json（revision 4）
- source snapshot：`1ba1fb479208a4baba31a6d0dbdc4b9f75145bca4324660dc548bdee13ae5882`
- test snapshot：`f0eb7878e306430395965f463547dae4db79046efae4b8a64231cbfb9951f1f9`

## 命令与结果

1. 隔离依赖：`test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"`
   - 退出码 0；安装 pytest-9.2.0（iniconfig-2.3.1、packaging-26.4、pluggy-1.7.0）
   - test_deps 目录：`/tmp/tmp.kqlsI7w09H`
2. `PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py`
   - 退出码 0；`11 passed in 0.11s`

## 收集与回归

- 收集 11 条测试，全部通过；6 条新增 Kotlin 回归均被实际收集执行。
- 覆盖率（jvm.py）：201 statements，180 covered，21 missed，statement/line 89.55%。

## 结论

通过。
