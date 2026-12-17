# unit_test 报告（attempt 0008）

- 阶段: unit_test
- 状态: passed
- source_snapshot: `e6c55ab138b1a2d7dba8770f2d206e28a99baf3b0d908e09a3c1a4f20eaed3ec`
- test_snapshot: `b287cad00ee75f4a85f76ffd2f5ebfbd6f915ee67b42bf794f841840bfea9338`

## 测试命令与退出码

- 命令：`go test -count=1 ./...`
- 退出码：0
- Go 版本：go1.24.4 linux/amd64

## 测试结果

```
ok  	github.com/mitchellh/mapstructure	0.010s
```

## 覆盖率

- 口径：statement（`go test -count=1 -coverprofile=coverage.out ./...` + `go tool cover -func`）
- 实测 statement 覆盖率：89.3%
- 阈值：任务未给定，按实测报告，不虚构达标值
- 覆盖率通过：是（无阈值约束）

## 结论

`go test -count=1 ./...` 退出码 0，全部既有用例通过；statement 覆盖率 89.3%。unit_test 判为 **passed**。
