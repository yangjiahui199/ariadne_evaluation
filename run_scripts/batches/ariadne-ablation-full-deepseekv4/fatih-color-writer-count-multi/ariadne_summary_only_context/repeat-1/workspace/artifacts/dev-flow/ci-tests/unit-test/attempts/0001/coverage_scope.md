# 覆盖率口径与范围

- 命令：`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 -coverprofile coverage.out ./...`
- 范围（scope）：包 `github.com/fatih/color`（业务根目录 `.`，模块单包）。
- 口径：Go 语句覆盖率（statement coverage），由 `go test -coverprofile` + `go tool cover -func` 实测。
- 实测结果：`total: (statements) 91.0%`。
- 任务未规定覆盖率阈值（plan.json constraints.coverage 明确“任务未规定覆盖率阈值，不自行设定”），故 `coverage_passed=true` 仅表示实测覆盖率已按真实口径记录、不因阈值判定失败。
- 被测新增用例：`TestColorWriterCount_Enabled`（覆盖 Fprint/Print/Fprintf/Printf/Fprintln/Println 的返回 n 与写出字节）与 `TestColorWriterCount_Disabled`（覆盖 NoColor/DisableColor/NO_COLOR 三种禁用路径）。
