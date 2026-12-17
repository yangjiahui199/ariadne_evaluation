# 05 — 完善 --jsonl 表达式入口与用法校验（TODO-019/020/021）

## 结论

实现完成，待 CI 验证。四项实现门禁全部 passed。

## 需求映射

- REQ-022（位置表达式入口可用）→ TODO-019：runMain 保留位置参数作为表达式（`c.Args()[0]`），--jsonl 分支继续传入 runJSONL。
- REQ-023（-e/--expr-file 入口可用）→ TODO-019：runMain 保留 `c.String("expr-file")` 读取表达式。
- REQ-024（双入口报用法错误退出 1）→ TODO-019：`c.String("expr-file") != "" && len(c.Args()) > 0` 时报错退出 1。
- REQ-025（表达式语法错误报用法错误退出 1）→ TODO-019：runJSONL 中 `jmespath.Compile` 失败经 errMsg 报 SyntaxError 退出 1（位置参数与 -e 两条路径均覆盖）。
- REQ-026（--ast 与 --jsonl 组合报用法错误退出 1）→ TODO-019：`c.Bool("ast")` 时报错退出 1。
- REQ-027（实际开启 --unquoted 与 --jsonl 组合报用法错误，--unquoted=false 不算开启）→ TODO-019：`c.Bool("unquoted")` 为 true 时报错退出 1；false 不报错；旧模式不变。
- REQ-028（README 更新）→ TODO-020：README 新增 JSON Lines Mode 章节。
- REQ-029（补充回归测试）→ TODO-021：jsonl_test.go 新增 8 个测试。

## 代码变更

- `jp.go`：runMain 在 `--jsonl` 下新增用法校验块（--ast/--unquoted/双入口），保持旧模式不变。
- `jsonl_test.go`：新增 8 个 runMain 层测试（复用 newFullCLIContext/captureStdoutStderr）。
- `README.md`：新增 JSON Lines Mode（--jsonl）章节。

## 验证

- `gofmt -l jp.go jsonl.go jsonl_test.go`：clean。
- `go vet ./...`：passed。
- `go build ./...`：passed。
- `go test ./...`：ok，48 个测试全部通过。
- `go test -coverprofile=coverage.out ./...`：覆盖率 76.1%（无额外阈值）。
- `make test`：bats 11/11 ok，jp-compliance OK。

## 快照

- source_snapshot：`e2194da28f44a3bee08ea675e79c177efd9a656d8dda61af974558da5efe8e6f`
- test_snapshot：`2a4af3d59ad5868edee5afe4dd43ccd6c4e155392fa576180d742b59e9c08a55`
- review_snapshot：`0cf92fb3f24e6438fa6b61806a0bcfef39358d495137538e2777b2aa9ac36ff0`

## 约束遵守

- 未使用、未引用、未复制旧客户端查询别名参考表。
- 未修改受保护路径与 go.mod/go.sum。
- 未执行 CI compile/deploy/functional_test 与 AB/CD。
- invalidated_nodes：ci_test（源码与测试均变化）。
