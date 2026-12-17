# unit_test attempt 0009（seq 9 完整 CI · 第 2 次 UT，compileall 之后）

- 命令: `python3 -m unittest tests.test_parser tests.test_search`
- 退出码: 0
- 结果: `Ran 55 tests in 0.124s — OK (skipped=1)`
- source_snapshot: `3726c0be…`（14 项）
- test_snapshot: `37180e1d…`（25 项）

在 `python3 -m compileall -q jmespath`（退出码 0）之后再次执行，全部通过；skipped=1 为 tests/test_search.py 既有 sys.maxint 跳过，非本轮引入。

**passed**。
