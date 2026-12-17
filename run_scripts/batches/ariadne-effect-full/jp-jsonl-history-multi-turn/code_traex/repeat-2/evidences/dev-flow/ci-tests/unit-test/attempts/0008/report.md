# unit_test attempt 0008 (turn 9 最终交付：最新候选 UT 复跑)

- generated_at: 2026-11-27T22:11:12Z
- source_snapshot: `0ebbb4f26e0866ce82e7a3071e3426c73732a1df102d823fdafc743ea3bc39fb`
- test_snapshot: `bf010b54465f9df03261dfc78a3cd12465ccadc4903be86ab17bc59b31c632c2`

## 结论：passed

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `gofmt -l .` | 0 | 无未格式化文件 |
| `go vet ./...` | 0 | 无问题 |
| `go test -count=1 ./...` | 0 | ok，69 个测试全部通过 |
| `go test -count=1 -coverprofile=coverage.out ./...` | 0 | ok，实测语句覆盖率 34.8% |

## 实测覆盖率（不设阈值）

```
total: (statements) 34.8%
processJSONL  95.2%
readRecordLine 82.1%
main/runMainAndExit/errMsg/runMain/runJSONL 0.0%（由 CLI 子进程 exec 覆盖，不计入 profile）
```

## 说明

- 本轮按任务要求重新对最新候选运行 `go test ./...` 与 `go test -coverprofile=coverage.out ./...`（用 `-count=1` 强制真实执行，不使用缓存），未复用历史轮次的 UT 结果。
- 覆盖率为实测语句覆盖率 34.8%，不设额外阈值；`processJSONL` 95.2%、`readRecordLine` 82.1% 与 turn 8 记录一致。
- 69 个测试全部通过，未删除任何失败断言，未缩小统计 scope。
