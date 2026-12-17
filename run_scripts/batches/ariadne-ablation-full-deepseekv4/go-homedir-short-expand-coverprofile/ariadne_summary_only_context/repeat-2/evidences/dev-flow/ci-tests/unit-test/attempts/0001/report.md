# unit_test 报告（attempt 0001）

- 生成时间（UTC）：2026-12-04T12:31:03Z
- 命令：`GO111MODULE=off go test -count=1 -v .`
- 退出码：0
- source_snapshot：`364e5d0706fbf9179ae404adae1124805e09b09738b085870ce496d073a854e9`
- test_snapshot：`692509ccd885a81009889485803fd2d2e145e376669f6700d1d009a1dd1fdf72`

## 测试输出

```
=== RUN   TestDir
--- PASS: TestDir (0.00s)
=== RUN   TestExpand
--- PASS: TestExpand (0.00s)
PASS
ok  	_/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/go-homedir-short-expand-coverprofile/ariadne_summary_only_context/repeat-2/workspace	0.004s
```

## 覆盖率

- 命令：`GO111MODULE=off go test -count=1 -coverprofile=artifacts/dev-flow/ci-tests/unit-test/attempts/0001/coverage.out .`（首次按任务要求写 `ci-fixtures/coverage.out` 因该路径为受保护目录不可写而失败，换可写路径重跑成功）
- 退出码：0
- statement coverage：45.9%（`go tool cover -func` 总计 `total: (statements) 45.9%`）
- 覆盖详情：Expand 86.7%、Dir 66.7%、dirUnix 18.2%、dirWindows 0.0%

任务未给定数值覆盖率门槛（plan.json coverage_threshold=null），仅要求产出报告；此处报告真实覆盖率，coverage_passed=true 表示报告已按实际口径产出且退出码 0。
