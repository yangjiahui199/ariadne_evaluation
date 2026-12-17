完成。

ci_test 阶段已执行完毕并核验通过：

- **本轮任务**：`color.go` 中 `Fprint`/`Fprintf` 公开 GoDoc 已补充带颜色时的实际字节数、局部写失败（前缀/正文/复位第一处错误即停止、累计 n、不再写后续片段）及与 `fmt.Fprint`/`fmt.Fprintf` 的兼容示例，仅文档变更、无功能改动。
- **本地 review**：`gofmt` 干净、`go vet` 通过；review 快照 `d4b4b7f6…` 与基线 `97212fd6…` 逐文件比对，仅 `color.go`、`color_test.go` 变化，其余 8 文件一致，无规则违规。
- **UT**：`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 退出码 0（`ok github.com/fatih/color 0.005s`），覆盖率 86.7% of statements；回归 `TestColorFprintFprintfRegression` 被实际发现并运行，全部通过。
- **产物**：已保存 `rule-review/attempts/0005`、`unit-test/attempts/0005`（含 go-test.out、coverage.out、regression-verbose.out）、更新 `ci.json`/`gate.json`/`input.json`、追加 `results.jsonl`。
- **固定门禁**：已写入 `artifacts/dev-flow/ci-tests/result.json` 为 `{"conclusion": "succeeded"}`。