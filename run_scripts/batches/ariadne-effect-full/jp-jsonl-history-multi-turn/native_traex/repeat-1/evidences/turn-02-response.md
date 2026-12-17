已完成本轮 JSONL 基础能力实现与验证，全程本地完成，未执行 CI 编译/部署/功能测试阶段，也未执行 AB/CD。

## 实现内容

**`jp.go`** 新增 `--jsonl` 模式，旧模式保持不变：

- 新增 `--jsonl` 布尔 flag。
- `runJSONL`：从 stdin 或 `-f/--filename` 打开输入，交给管线处理。
- `runJSONLPipeline`：`jmespath.Compile` 只编译一次（坏表达式在读取前即报错）。
- `runJSONLReader`：用 `bufio.Reader.ReadBytes('\n')` 逐行读取，每读一行立刻写入结果——stdin 未关闭（EOF 未到）时也即时输出完整记录；空输入无输出、退出 0。
- `jsonlContent`：剥离末尾 `\n` 与可选 `\r`，支持 LF/CRLF/末行无换行；纯空白行判定为空白行跳过。
- 物理行号：每读到一个物理行（含空白行）`lineNum++`，坏 JSON 报错 `Error parsing input json on line N: ...` 并以非零码（2）停止；退出码沿用旧模式约定（JSON 解析 2、表达式/求值 1、序列化 3）。
- 输出始终为紧凑 JSON（`json.Marshal`），null 结果同样输出 `null`。

**`test/cases/search.bats`** 新增 10 个 CLI 回归用例（多行顺序、紧凑输出、null、空白行、CRLF、末行无换行、空输入、`-f` 文件、坏 JSON 行号、坏表达式）。

**`jp_test.go`** 新增 12 个 Go 单测，覆盖顺序/空输入/CRLF/末行无换行/空白行跳过且计入行号/坏 JSON 即停/坏表达式提前失败/流式即时输出（io.Pipe 验证 stdin 仍开启时结果先于 EOF 产出）。

## 验证结果

- `go test ./...` → `ok ... (cached)`，退出 0。
- `go test -coverprofile=coverage.out ./...` → `coverage: 34.5% of statements`，退出 0。
  - 分函数：`errMsgCode` 100%、`jsonlContent` 100%、`runJSONLReader` 92.9%、`runJSONLPipeline` 83.3%、`writeJSONLResult` 83.3%；`main`/`runMainAndExit`/`runMain`/`runJSONL`/`errMsg` 为 0%（这些是 CLI 入口，依赖 `cli.Context`/`os.Stdin`/`os.Stdout`，由 bats 在 CLI 层覆盖，不计入 Go 覆盖率）。
- bats CLI 用例：`21 tests, 20 ok, 1 skipped`（skipped 为既有的“大数非科学计数法”用例），退出 0。
- JMESPath 合规测试（旧模式回归）：`OK`。
- `gofmt -l` 干净、`go vet ./...` 通过、`go test -race -run TestJSONL ./...` 通过。

## 备注

- 覆盖率是实测值，未设阈值。
- `coverage.out` 为覆盖命令产物（未跟踪文件），按需可删除；`./jp` 二进制已被 `.gitignore` 忽略。
- 本轮未使用你之前提供的参考别名表，仅实现 JSONL 基础能力。