# unit_test 报告（ci_test 阶段，attempt 0003）

- 时间（UTC）：2026-11-27T20:23:35Z
- 结论：passed
- 代码快照：source_snapshot=ed55c9aa...（jp.go）、test_snapshot=abf738d1...（jp_test.go），与 implementations/source.json 一致
- 覆盖率口径：语句（statements），无阈值要求

## 命令与结果

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `go test ./...` | 0 | ok github.com/jmespath/jp 0.503s |
| `go test -coverprofile=coverage.out ./...` | 0 | ok github.com/jmespath/jp 0.542s coverage: 39.4% of statements |
| `go test -v ./...` | 0 | PASS（53 个测试） |
| `go vet ./...` | 0 | 无告警 |
| `gofmt -l jp.go jp_test.go` | 0 | 无输出（格式干净） |

## 实测覆盖率

- 总语句覆盖率：39.4%
- processJSONL：95.2%
- readRecordLine：82.1%
- main/runMainAndExit/errMsg/runMain/runJSONL：0.0%（由 CLI 子进程集成测试覆盖，不属于同进程 coverage profile 统计范围）

## 覆盖的关键行为

- 字节长度边界：N 允许、N+1 记录错误（LF/CRLF/末行无换行三种行结束）。
- 多字节 UTF-8 按原始字节计数。
- 空白行先检查长度：限制内空白行跳过、超长空白行视为记录错误。
- 超长行恢复：stop 保留已输出并退出 2；skip 有界丢弃后继续读下一条并最终退出 2。
- 非法 N（越界/非整数）与旧模式显式传入 --on-error/--max-record-bytes 均退出 1。
- 流读/写错误退出 3，on-error stop/skip 策略与物理行号报错，旧模式回归。

## 结论

`go test ./...` 与 `go test -coverprofile=coverage.out ./...` 均退出 0，53 个测试全部通过，实测语句覆盖率 39.4%，无额外阈值要求，unit_test 通过。
