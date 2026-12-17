# unit_test 报告（attempt 0007，T9 编译前首次 UT）

- 节点：`dev_flow_ablation/ci_test`
- 阶段：`unit_test`
- 生成时间（UTC）：2026-12-05T16:16:30Z（本地时间戳 2026-12-05T15:16:30Z 附近）
- 结论：`passed`

## 命令与结果

命令：`python3 -m unittest tests.test_parser tests.test_search`

退出码：`0`

输出（尾部）：

```
Ran 57 tests in 0.170s

OK (skipped=1)
```

- 全部 57 个测试通过，1 个跳过（既有 `skipped=1`，非新增 skip/skipIf/skipUnless）。
- 新增缓存顺序/竞态回归与既有解析/错误消息/搜索用例全部通过。
- 未放松断言、未使用真实外部服务。

## 覆盖率（.coveragerc 口径，branch=True，include jmespath/*）

| 口径 | 数值 |
| --- | --- |
| statement | 72.49% |
| branch | 51.69% |
| total | 67.83% |

任务未设定覆盖率阈值，以上为如实报告。原始报告：`coverage-report.txt`，JSON：`coverage.json`。

结论：`passed`。
