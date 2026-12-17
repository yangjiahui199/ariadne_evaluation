# 覆盖率口径（attempt 0008）

- 覆盖率命令：`go test -count=1 -coverprofile=coverage.out ./...`（模块根目录单包 `github.com/mitchellh/mapstructure`）
- 覆盖率口径：statement（`go tool cover -func` 的 statements 口径）
- 覆盖率范围：mapstructure 包（模块根目录全部 .go 文件）
- 覆盖率阈值：任务未给定（`plan.coverage.threshold=null`），按实测报告，不虚构达标值
- 实测 statement 覆盖率：89.3%
- 退出码：0
