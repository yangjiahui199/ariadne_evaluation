# unit_test 报告（attempt 0007，完整 CI 轮）

- 命令（run1）：`go test -count=1 ./...`
- 本地构建：`go build ./...`（见 compile/attempts/0001）
- 命令（run2）：`go test -count=1 ./...`
- 覆盖率命令：`go test -count=1 -coverprofile=coverage.out ./... && go tool cover -func=coverage.out`
- cwd：`.`
- 退出码：run1 `0`，run2 `0`
- 结果：

```
ok  	github.com/mitchellh/mapstructure	0.010s
```

## 覆盖率（mode=set，语句覆盖率，任务口径 = 本包 `github.com/mitchellh/mapstructure`）

```
total: 89.4% of statements
```

关键函数覆盖：
- `decodeMap`：100.0%
- `decodeMapFromStruct`（struct→map 路径）：94.4%
- `structHasConfigTags`（新增辅助）：88.9%
- `decodePtr`（map→struct 反向路径，未改动）：90.5%

完整逐函数覆盖见 `coverage-func.txt`，原始 profile 见 `coverage.out`，原始命令输出见 `go-test.stdout`（run1）、`go-test-2.stdout`（run2）与 `coverage-stdout.txt`，退出码见 `exit-code.txt`（run1）、`exit-code-2.txt`（run2）。

## 结论

`go test -count=1 ./...` 两次执行退出码均为 0，全部测试通过；`go build ./...` 退出码 0（本地构建成功）；无 t.Skip、无削弱断言、无外部服务。UT 阶段 passed。
