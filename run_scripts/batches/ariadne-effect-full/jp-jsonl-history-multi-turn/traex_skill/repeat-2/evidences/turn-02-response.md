已完成 `--jsonl` 模式的实现、回归测试与本地验证。

## 实现内容（`jp.go`）

- 新增 `--jsonl` 布尔标志。
- `runJSONL`：先用 `jmespath.Compile(expression)` **编译一次**，语法错误沿用旧模式的带定位高亮报错；随后打开 `-f/--filename` 文件或 `os.Stdin`。
- `processJSONL`（可注入 reader/writer 便于测试）：
  - 用 `bufio.Reader.ReadBytes('\n')` 逐行读取，支持 LF、CRLF（去掉末尾 `\n` 再 `\r`）与末行无换行。
  - 空白行（`TrimSpace` 为空）跳过，但**仍递增物理行号**，错误信息用该行号（如 `Error parsing input json on line 3`）。
  - 每行 `json.Unmarshal` 后用同一编译结果求值，`json.Marshal` 输出紧凑 JSON（含 `null`），逐行立即写出——stdin 仍开启时即输出完整记录，不等待 EOF。
  - 坏 JSON → stderr 报错并以退出码 2 停止（不再处理后续行）；空输入无输出、退出 0。
- 旧模式逻辑未改动，仅在 `--ast` 之后、旧模式之前插入 jsonl 分支。

## 回归测试

- 新增 `jp_test.go`（Go 单测）：基础、null 结果、null 行、空白行跳过、LF/CRLF/混合/无换行、空输入、坏 JSON 停止、坏行物理行号计数、`io.Pipe` 流式输出（stdin 未关闭即输出）、`-f` 文件、坏表达式。
- 补充 `test/cases/search.bats` 4 个 CLI 用例。

## 验证结果

- `gofmt`、`go vet ./...`、`go build ./...` 均通过。
- `go test ./...` → `ok github.com/jmespath/jp`（全部 12 个测试 PASS）。
- `go test -coverprofile=coverage.out ./...` → **实测覆盖率 35.5% of statements**（未设阈值）。

按函数细分：`runJSONL` 78.6%、`processJSONL` 80.0%、`errMsg` 100.0%；`main`/`runMainAndExit`/`runMain` 为 0.0%（它们直接调用 `os.Exit` 或依赖全局 stdin/stdout，未做进程级单测，因此整体覆盖率为 35.5%）。

- BATS CLI 用例：`1..15`，14 通过、1 跳过（既有 skip），新增 4 项全部通过。

未执行 CI 编译/部署/功能测试与 AB/CD；本轮仅使用 go test 与本地 bats 验证。`coverage.out` 按你的指令生成于仓库根目录，`jp` 二进制已被 `.gitignore` 忽略。