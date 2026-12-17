# 覆盖率口径与范围

- scope：mapstructure 包（模块根目录全部 `.go` 文件），即 `github.com/mitchellh/mapstructure` 包。
- 口径：`go test -cover ./...` 的 statement 覆盖率。
- 覆盖率命令：`go test -count=1 -coverprofile=artifacts/dev-flow/ci-tests/unit-test/attempts/0001/coverage.out ./...`
- 阈值：任务未给定（null），按实测报告，不虚构达标值。
- 实测 statement 覆盖率：89.4%（`go tool cover -func=coverage.out` 的 total statements）。
