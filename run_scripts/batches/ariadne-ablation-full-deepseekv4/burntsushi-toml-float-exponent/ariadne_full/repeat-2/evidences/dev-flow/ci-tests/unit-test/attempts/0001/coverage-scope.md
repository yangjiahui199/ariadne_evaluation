# 覆盖率口径（coverage scope）

- 任务/计划未指定数值覆盖率阈值（`constraints.coverage_requirement`：如实报告实际覆盖率，不编造达标结论）。
- 本次按 Go 默认语句覆盖率口径测量：`go test -count=1 -cover ./...`。
- 分母范围：模块内唯一含测试的包 `github.com/BurntSushi/toml`（`encode.go`、`decode.go`、`lex.go`、`parse.go` 等业务源码）；`cmd/*`、`internal/*`、`ossfuzz` 无测试文件，不产生可测语句覆盖率，未纳入语句覆盖率汇总。
- 实测 statement coverage = 91.6%；line/branch 覆盖率未单独统计（Go 默认 `-cover` 仅提供语句口径）。
- coverage_passed=true 表示覆盖率测量成功且无阈值被违反（无阈值），非宣称达到某个未规定的目标值。
