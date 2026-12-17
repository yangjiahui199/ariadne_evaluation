# unit_test 报告（本轮真实执行）

- 执行时间（UTC）：2026-11-27T20:51:43Z 起
- source_snapshot：`8846b1f09947e1087af5b91229f42e0e39f7b367f1a0733543499d81000da6d5`
- test_snapshot：`d234d2b645fc38d0c8ba78652901bed149e99b17f69f3d096a13498e452d5f02`
- Go 版本：`go1.24.4 linux/amd64`

## 结果

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `go test ./...` | 0 | `ok github.com/jmespath/jp` |
| `go test -coverprofile=coverage.out ./...` | 0 | `coverage: 84.4% of statements` |

## 实测覆盖率（不设额外阈值）

语句覆盖率（statement）：**84.4%**

`go tool cover -func=coverage.out` 明细（仅业务源文件 `jp.go`）：

| 函数 | 覆盖率 |
| --- | --- |
| main | 0.0% |
| appFlags | 100.0% |
| runMainAndExit | 0.0% |
| errMsg | 100.0% |
| reportSyntaxError | 66.7% |
| runMain | 83.7% |
| runJSONL | 92.3% |
| decodeRecord | 100.0% |
| readRecord | 100.0% |
| runJSONLStream | 91.8% |
| runSingle | 81.8% |
| runSingleStream | 78.3% |
| total | **84.4%** |

## 原始证据

- `go-test.log`：go test ./... 原始输出与退出码
- `coverage.log`：覆盖率命令原始输出与退出码
- `coverage.out`：覆盖率原始文件
