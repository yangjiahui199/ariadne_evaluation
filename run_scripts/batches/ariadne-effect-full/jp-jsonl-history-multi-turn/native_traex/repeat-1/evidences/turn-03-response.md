已完成 `--on-error=stop|skip` 并完成本地验证，全程本地完成，未执行 CI 编译/部署/功能测试阶段，也未执行 AB/CD。

## 实现内容

**`jp.go`** 在既有 JSONL 基础上新增：

- 新增 `--on-error` `StringFlag`，默认值 `stop`。
- `runJSONL` 先校验选项值：非 `stop`/`skip` → stderr 报错并退出 1。
- `evalJSONLLine` 用 `json.Decoder` 精确区分三类记录错误，全部带物理行号：
  - 坏 JSON（首个值解析失败）→ `Error parsing input json on line N: ...`
  - 同一行多个 JSON 值（首个值后还能再解析出一个值）→ `... multiple JSON values on a single line`
  - 尾随垃圾（首个值后剩余内容非法）→ `... trailing content is not valid JSON: ...`
  - 单条求值错误 → `Error evaluating JMESPath expression on line N: ...`
- 退出码语义：
  - 记录错误 → `stop` 立即停止并退出 2（保留已输出内容）；`skip` 跳过并继续，最终只要出现过记录错误就退出 2。
  - 流读/写错误（含打开输入文件失败）→ 立即停止退出 3（`writeAll` 检查短写/错误）。
  - 无错误 → 0；非法选项值 → 1；表达式编译错误仍为 1（沿用旧行为）。
- 保留了上一轮全部能力（逐行、紧凑 JSON、null、空白行跳过且计入物理行号、LF/CRLF/末行无换行、空输入退出 0、表达式只编译一次、stdin 未关闭时即时输出）。

## 测试补充

**`jp_test.go`**（新增/更新 17 个用例）：更新签名与 helper，新增多 JSON 值、尾随垃圾、求值错误、`skip` 继续且退出 2、`skip` 无错退出 0、`stop` 显式、写错误退出 3（关闭管道）、读错误退出 3（故障 reader）等。

**`test/cases/search.bats`**（新增 7 个，收紧既有退出码断言）：`--on-error` 默认 stop、显式 stop、skip 继续+退出 2、skip 行号报 stderr、非法选项值退出 1、多 JSON 值拒绝、尾随垃圾拒绝。

## 验证结果

- `go test ./...` → `ok`，退出 0。
- `go test -coverprofile=coverage.out ./...` → `coverage: 44.6% of statements`，退出 0。
  - JSONL 核心：`evalJSONLLine` 100%、`jsonlContent` 100%、`runJSONLReader` 96.6%、`runJSONLPipeline` 83.3%、`writeAll` 83.3%；`main`/`runMainAndExit`/`errMsg`/`runMain`/`runJSONL`/`validOnError` 为 0%（CLI 入口依赖 `cli.Context`/`os.Stdin`/`os.Stdout`，由 bats 在 CLI 层覆盖，不计入 Go 覆盖率）。
- bats CLI 用例：`28 tests, 27 ok, 1 skipped`（skipped 为既有“大数非科学计数法”），退出 0。
- JMESPath 合规测试（旧模式回归）：`OK`。
- `gofmt -l` 干净、`go vet ./...` 通过、`go test -race -run TestJSONL ./...` 通过。

## 备注

- 覆盖率是实测值，未设阈值。
- `jp_test.go` 为新增未跟踪文件，`coverage.out` 为覆盖命令产物（未跟踪），`./jp` 已被 `.gitignore` 忽略。
- 本轮未使用参考别名表；`--on-error` 校验仅在 `--jsonl` 路径生效（该选项仅对 JSONL 模式有意义）。