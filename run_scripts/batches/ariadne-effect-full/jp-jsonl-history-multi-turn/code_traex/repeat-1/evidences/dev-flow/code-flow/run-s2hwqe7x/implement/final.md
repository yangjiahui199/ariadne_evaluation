完成。

本阶段（dev_flow/implement）已实际完成并核验通过，固定结果文件已写入 `artifacts/dev-flow/implementations/result.json`，`conclusion=succeeded`。

**实现内容**
- `jp.go`：新增 `--jsonl` BoolFlag，并在 `runMain` 增加 jsonl 分支分发（ast/单文档模式之外）。
- `jsonl.go`（新增）：`runJSONL` 在读取循环前 `jmespath.Compile` 只编译一次表达式；`processJSONL` 用 `bufio.Reader` 逐行读取（stdin 或 `-f`），空白行跳过但计入物理行号，`TrimRight("\r\n")` 兼容 LF/CRLF/末行无换行，空输入无输出退出 0；每行 `json.Marshal` 紧凑逐行输出（含 `null`），直接写 `os.Stdout` 无缓冲做到即时输出；坏 JSON 行向 stderr 报错（含物理行号）并以退出码 2 停止。
- `jsonl_test.go`（新增）：15 例回归测试覆盖逐行读取/输出/null/空白行/CRLF/末行无换行/空输入/坏 JSON 停止与行号/语法错误在读前报错/运行时错误停止/流式即时输出。

**本地 review 与 UT 实测结果**
- `gofmt -l *.go`：clean；`go vet ./...`：通过。
- `go test ./...`：ok（15 例全 PASS）。
- `go test -coverprofile=coverage.out ./...`：**coverage 30.8% of statements**（无额外阈值；processJSONL 85.2%、errMsgTo 100%）。
- 旧模式回归：`make test` 通过（bats 11 例 + jp-compliance 全 OK），单文档/-u/-c/-f/--ast/--version 行为不变。
- 本轮未使用参考别名表；未执行 CI compile/deploy/functional_test 与 AB/CD。

**产物与快照**（均已落盘）
- source_snapshot `21c99e97…`、test_snapshot `d288ec5a…`、review_snapshot `b0a82444…`；review 与 baseline 比对仅新增 `jsonl.go`/`jsonl_test.go`、修改 `jp.go`，未触碰受保护路径。
- 四项实现门禁（todos_implemented/diff_valid/scope_valid/snapshot_recorded）全部 passed；`invalidated_nodes=["ci_test"]`。