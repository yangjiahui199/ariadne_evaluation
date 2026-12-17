# 覆盖率口径

- scope: `github.com/mitchellh/mapstructure` 包（模块根目录全部 `.go` 文件，含 `mapstructure.go`、`decode_hooks.go`、`error.go`）。
- 口径: `go test -cover ./...` 的 statement（语句）覆盖率。
- 阈值: 任务未给定覆盖率阈值，按实测报告，不虚构达标值。
- 实测: `89.4% of statements`（`go test -count=1 -coverprofile=... ./...`）。

关键函数行覆盖（来自 `go tool cover -func`）：

- `decodeMapFromStruct`（struct→map 路径）: 94.7%
- `isLeafStruct`（叶值判定）: 85.7%
- `decodeStructFromMap`（map→struct 正向路径）: 95.7%
- total: 89.4%
