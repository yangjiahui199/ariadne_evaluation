# unit_test 尝试 0004（turn 9 完整 CI 第二次 UT，compileall 后）

- 状态：passed
- source snapshot：`1ba1fb479208a4baba31a6d0dbdc4b9f75145bca4324660dc548bdee13ae5882`
- test snapshot：`f0eb7878e306430395965f463547dae4db79046efae4b8a64231cbfb9951f1f9`

## 命令与结果

`PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py`
- 退出码 0；`11 passed in 0.18s`

## 结论

compileall 后回归 UT 通过。
