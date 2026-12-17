# Unit test：Compare(a, b UUID) int（本轮完整 CI 实际执行）

- 结论：passed
- source_snapshot：`e34f3bc64cb4374be05f1a18ba06f333b40a421bf8c9b06a7e378655e2ff951c`（17 项）
- test_snapshot：`f260d818a2bd835a28be94c4dd14e3b5bc2af95e0800ce1d0d3d47c1b5fe9775`（6 项）
- 时间：2026-12-05T15:13:03Z

## 命令、退出码与结果

| 序号 | command | exit_code | result |
| --- | --- | --- | --- |
| 1 | `go test -count=1 ./...` | `0` | `ok  	github.com/google/uuid	0.109s` |
| 2 | `go build ./...` | `0` | （无输出，构建成功） |
| 3 | `go test -count=1 ./...` | `0` | `ok  	github.com/google/uuid	0.051s` |

原始输出见 `raw.log`（第 1 次 go test）、`build.log`（go build）、`raw2.log`（第 3 次 go test）；完整 verbose 输出见 `verbose.log`。

## 回归用例实际发现与执行

`go test -count=1 -list 'Compare' ./...` 实际发现 6 个测试函数：

- `TestCompare`
- `TestCompareEveryBytePosition`
- `TestCompareUnsignedBytes`
- `TestCompareNotVersionOrTimeOrdering`
- `TestCompareTransitivity`
- `TestCompareSortStable`

`go test -count=1 -v ./...` 全部 PASS（含上述 6 个 Compare 回归与包内既有测试）。五类回归场景（相等、首个不同字节、尾部不同、反向/反对称、排序集成）均有对应实际运行的用例。

## 覆盖率（记录，非门禁）

计划 `coverage_required = false`，不作为本任务门禁。`go test -count=1 -cover ./...` 实测语句覆盖率 87.7%（`ok github.com/google/uuid ... coverage: 87.7% of statements`），输出见 `cover.log`。

## 约束核对

- 未跳过旧用例：`go test -count=1 ./...` 运行包内全部测试（含既有 `uuid_test.go`、`null_test.go`、`seq_test.go`、`sql_test.go`、`json_test.go`），退出码 0。既有 `seq_test.go` 的 `TestClockSeqRace` 通过 `--regressions` flag 跳过，属基线原有行为（`seq_test.go` 未改动），与本交付无关。
- 未放宽断言：`util_test.go` 中无 `t.Skip`/`t.SkipNow`/build tag，断言保持 `-1/0/+1` 严格语义。
- 未使用真实外部服务：`util_test.go` 无 `http`/`net`/`Dial`/`Listen`/`exec.Command` 等调用，仅确定性进程内输入。
