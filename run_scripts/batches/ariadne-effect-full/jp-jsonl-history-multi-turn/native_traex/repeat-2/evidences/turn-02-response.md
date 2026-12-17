已完成本轮 JSONL 基础能力实现并自测。结果如下。

## 实现（`jp.go`）

- 新增 `--jsonl` 布尔标志；`runMain` 在 `--ast` 之后、旧模式之前分流到 `runJSONL`，旧模式逻辑保持不变。
- `runJSONL`：先用 `jmespath.Compile(expression)` 编译一次，之后逐行复用 `compiled.Search`，满足「表达式只编译一次」；输入来自 stdin 或 `-f/--filename`。
- `processJSONL`（核心，独立函数便于单测）：
  - `bufio.Reader.ReadBytes('\n')` 逐行读取，无行长上限；
  - `TrimSuffix("\n")` + `TrimSuffix("\r")` 处理 LF / CRLF / 末行无换行；
  - 空白行跳过但 `lineNumber` 仍自增（计入物理行号）；
  - 每行 `json.Unmarshal` 后求值并 `json.Marshal`（紧凑）输出，`null` 结果自然输出为 `null`；
  - 读到完整行立即写 stdout（`os.Stdout` 无缓冲），流式输出不等待 stdin 关闭；
  - 坏 JSON 立即报错并停止，返回退出码 2（非零），错误信息带物理行号；
  - 空输入无输出、返回 0。

## 测试

- 新增 Go 单测 `jp_test.go`（12 个用例）：基础、紧凑输出、null、空行跳过、纯空白行、CRLF、末行无换行、空输入、纯空行、坏 JSON 物理行号、坏 JSON 停止、求值错误行号。
- 新增 bats 回归 `test/cases/jsonl.bats`（8 个 CLI 用例，覆盖 stdin/文件/null/空行/CRLF/末行无换行/空输入/坏 JSON）。

## 本地 review 与验证

- `gofmt -l`、`go vet ./...` 干净；`go build ./...` 通过。
- 流式验证：`{ printf '{"foo":1}\n'; sleep 2; ...; } | timeout 0.5 ./jp --jsonl foo` 在 stdin 仍开启时即输出 `1`（rc 124 超时，证明首条已即时落盘）。
- `go test ./...`：**ok**（通过）。
- `go test -coverprofile=coverage.out ./...`：**ok，实测覆盖率 21.5%（statements）**；其中 `processJSONL` 单函数覆盖 85.2%，`main`/`runMain`/`runJSONL` 等 CLI 入口为 0%（由 bats 端到端覆盖）。
- `make test`（bats 19 例 + JMESPath compliance）：全通过。

## 说明

- 按约定本轮未执行 CI 的编译/部署/功能测试阶段，也未执行 AB、CD。
- 额外小改动：`gofmt -w` 顺带规范化了文件里两处既有非 gofmt 风格（`jmespath`/`urfave` import 排序、`compact` flag 的对齐空格），与功能无关。
- 产物 `coverage.out` 留在仓库根目录（未跟踪）；未使用参考别名表。