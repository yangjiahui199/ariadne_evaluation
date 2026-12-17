# unit_test 0007 覆盖率口径

- 命令：`go test -count=1 -coverprofile=coverage.out ./...`（退出码 0）。
- 口径：statement（语句）覆盖率，来自 `go tool cover -func=coverage.out` 的 `total:` 行。
- 范围：整个模块 `github.com/google/go-cmp`（所有包，与 `go test ./...` 一致），含无测试文件的 generated 包（testprotos/teststructs 计 0.0% 语句）。
- 结果：total statements 89.2%。
- 阈值：本轮有效需求计划（REQ-18/ACC-16）未指定覆盖率阈值，仅要求 go test/go build 退出码 0；此处按实测口径报告真实覆盖率，不据此设定或降低任何阈值。
