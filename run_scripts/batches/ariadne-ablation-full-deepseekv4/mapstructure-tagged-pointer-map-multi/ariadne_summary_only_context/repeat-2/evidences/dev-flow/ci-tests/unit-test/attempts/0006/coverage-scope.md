# 覆盖率口径（unit_test attempt 0006）

- 范围: mapstructure 包（模块根目录全部 .go 文件）
- 口径: `go test -cover ./...` 的 statement 覆盖率
- 阈值: 任务未给定（null），按实测报告，不虚构达标
- 实测: 89.3% of statements
- 命令: `go test -count=1 -coverprofile=artifacts/dev-flow/ci-tests/unit-test/attempts/0006/coverage.out ./...`
- 说明: 本轮为文档-only 变更，无新增/调整测试代码，覆盖率与基线一致，仅为如实记录。
