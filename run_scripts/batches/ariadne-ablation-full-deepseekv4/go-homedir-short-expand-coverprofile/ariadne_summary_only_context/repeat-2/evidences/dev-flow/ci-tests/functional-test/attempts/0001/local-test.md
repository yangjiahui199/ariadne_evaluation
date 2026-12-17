# functional_test 阶段本地功能回归报告（attempt 0001）

- 生成时间（UTC）：2026-12-04T12:31:03Z
- 命令：`GO111MODULE=off go test -count=1 -run TestExpand -v .`
- 退出码：0
- source_snapshot：`364e5d0706fbf9179ae404adae1124805e09b09738b085870ce496d073a854e9`
- test_snapshot：`692509ccd885a81009889485803fd2d2e145e376669f6700d1d009a1dd1fdf72`

## 输出

```
=== RUN   TestExpand
--- PASS: TestExpand (0.00s)
PASS
ok  	_/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/go-homedir-short-expand-coverprofile/ariadne_summary_only_context/repeat-2/workspace	0.004s
```

TestExpand 覆盖 A1-A6 全部用例，无 panic、无失败用例，退出码 0（A7）。
