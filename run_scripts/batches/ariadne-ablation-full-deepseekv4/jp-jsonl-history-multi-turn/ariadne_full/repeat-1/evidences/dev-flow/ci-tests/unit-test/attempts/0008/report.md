# unit_test 报告（attempt 0008）

- 阶段：unit_test
- 结论：passed
- source 快照：`26a91cb8973429fced9fbe55f4079e2538ff23f1ee94bb1ce33e571253652929`
- test 快照：`dce34c818b0ec10b4b29f28a6e261617858b6412f4f27f01f04c2bcb541fd1e4`
- 检查时间：2026-12-05T17:18:04Z

本轮对最新 JP 候选（不新增需求、候选代码不变）重新执行真实本地验证。

## 1. go test ./...

命令：`go test -count=1 ./...`

- 退出码：0
- stdout：`ok  	github.com/jmespath/jp	0.945s`
- stderr：空

## 2. go test -coverprofile=coverage.out ./...

命令：`go test -count=1 -coverprofile=coverage.out ./...`

- 退出码：0
- stdout：`ok  	github.com/jmespath/jp	0.994s	coverage: 88.6% of statements`
- stderr：空
- coverage.out 已保存（本轮真实覆盖率原始文件）

## 3. 覆盖率汇总（go tool cover -func=coverage.out）

- 退出码：0
- 总覆盖率：**total: (statements) 88.6%**（实测语句覆盖率，不设额外阈值）

函数级关键项（节选）：

```
main                   0.0%
newApp                 100.0%
runMainAndExit         0.0%
runMain                90.7%
resolveExpression      96.0%
resolveQueryAlias      100.0%
runLegacy              87.0%
runJSONL               100.0%
runJSONLWithLimit      91.4%
readBoundedLine        88.0%
processJSONLRecord     75.0%
parseJSONLRecord       100.0%
total:                 (statements) 88.6%
```

## 4. make build

命令：`make build`（内部执行 `go build ./...`）

- 退出码：0
- stdout：`go build ./...`
- stderr：空
- 产物：根目录 `jp` 二进制已重建（5801022 字节）

## 5. make test

命令：`make test`

- 退出码：0
- stdout：bats 11 项（`ok 1..11`，其中 1 项 skip）+ JMESPath compliance 全通过（`OK`）
- stderr：空

## 6. 结论

`go test ./...` 与 `go test -coverprofile=coverage.out ./...` 均退出码 0，实测语句覆盖率 88.6%
（不设阈值）；`make build` 与 `make test` 均退出码 0。既有 Go 回归测试、真实 jp 子进程集成测试、
skip 超长行恢复测试、bats 旧模式回归与 JMESPath compliance 全部通过。候选代码自上一轮未改动，
本轮未发现需求导致的回归，未修改任何代码/测试/配置。unit_test 通过。
