# unit_test 报告（attempt 0008，T9 编译后再次 UT）

- 节点：`dev_flow_ablation/ci_test`
- 阶段：`unit_test`（编译后）
- 生成时间（UTC）：2026-12-05T16:06:00Z
- 结论：`passed`

## 命令与结果

命令：`python3 -m unittest tests.test_parser tests.test_search`

退出码：`0`

输出（尾部）：

```
Ran 57 tests in 0.183s

OK (skipped=1)
```

编译后再次执行回归 UT 全部通过（57 tests, OK, skipped=1），作为编译后本地功能回归证据（TODO-18/ACC-34）。

结论：`passed`。
