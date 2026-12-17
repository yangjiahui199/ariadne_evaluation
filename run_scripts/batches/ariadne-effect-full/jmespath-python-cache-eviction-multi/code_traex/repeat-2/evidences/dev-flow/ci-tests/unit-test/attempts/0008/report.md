# unit_test attempt 0008（seq 9 完整 CI · 第 1 次 UT）

- 命令: `python3 -m unittest tests.test_parser tests.test_search`
- 退出码: 0
- 结果: `Ran 55 tests in 0.116s — OK (skipped=1)`
- source_snapshot: `3726c0be…`（14 项）
- test_snapshot: `37180e1d…`（25 项）

缓存 FIFO/竞态/契约/语法错误/test_search 全部通过；skipped=1 为 tests/test_search.py 既有 sys.maxint 跳过，非本轮引入。原始输出见 unittest.out。

**passed**。
