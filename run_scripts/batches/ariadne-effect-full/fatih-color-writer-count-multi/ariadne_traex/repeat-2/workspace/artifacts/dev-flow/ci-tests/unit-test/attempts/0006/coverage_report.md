# Coverage — Color.Fprint/Color.Fprintf 公开 GoDoc 文档说明

## 命令

```text
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 -coverprofile=artifacts/dev-flow/ci-tests/unit-test/attempts/0006/coverage.out ./...
```

```text
go tool cover -func=artifacts/dev-flow/ci-tests/unit-test/attempts/0006/coverage.out
```

## 退出码

- 覆盖率测试命令：`0`
- `go tool cover -func`：`0`

## 结果

```text
ok  	github.com/fatih/color	0.006s	coverage: 91.6% of statements
```

stderr 为空。

## 覆盖率

- 口径：`mode: set`，语句覆盖率（statement coverage）。
- 范围：包 `github.com/fatih/color`，Linux 构建下的业务源文件 `color.go`（`color_windows.go` 为 Windows 构建标签，Linux 不编译、不计入；测试文件不计入）。
- 总覆盖率：`total: (statements) 91.6%`。
- 关键函数：`Fprint` 100.0%、`Fprintf` 100.0%、`countingWriter.Write` 100.0%、`SetWriter` 100.0%、`UnsetWriter` 100.0%。
- 阈值：本轮计划无显式覆盖率阈值要求（`plan.constraints.coverage` 为空），如实上报实测值。
