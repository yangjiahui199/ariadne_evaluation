已完成 `--max-record-bytes=N`，并完成本地验证，全程本地完成，未执行 CI 编译/部署/功能测试阶段，也未执行 AB/CD。

## 实现内容

**`jp.go`**

- 新增 `--max-record-bytes` `IntFlag`，默认 `1048576`，合法范围 `1..67108864`（常量 `defaultMaxRecordBytes`/`maxMaxRecordBytes`）。
- `runJSONL` 校验范围，非法值 → 用法错误退出 1。
- `main` 改为检查 `app.Run` 返回错误并 `os.Exit(1)`，使 `--max-record-bytes=abc` 这类 flag 解析错误按用法错误退出 1（此前会被静默忽略而退出 0）。
- 旧模式：`runMain` 在非 JSONL 分支用 `c.IsSet` 检测显式传入的 `--on-error`/`--max-record-bytes` → 用法错误退出 1。
- 读取改为有界按行读取 `readJSONLLine`：
  - 逐字节读取，用 `pendingCR` 状态区分 LF 与 CRLF，长度只计内容字节、不含 LF/CRLF；长度 N 允许，第 N+1 个内容字节触发 `tooLong`。
  - 一旦超长即停止写入 `content`，调用 `discardJSONLLine` 有界丢弃剩余字节直到换行，因此超长记录不会整体驻留内存（最多保留 N 字节）。
  - 空输入返回「无字节读取」由调用方直接退出 0；末行无换行仍作为一行处理。
- `runJSONLReader` 中空白行在长度检查之后才判定：超长空白行是记录错误（报 `line N`），非超长空白行才跳过。
- `stop`：超长行报错后立即退出 2；`skip`：有界丢弃后继续读下一条，最终退出 2。流读写错误仍退出 3；无错误退出 0。

## 测试补充

**`jp_test.go`**（约 40 个用例）：更新 helper 签名（带 maxBytes），新增 `readJSONLLine` 的字节级单测（LF 边界、CRLF 不计入、裸 `\r` 计入、CRLF 空行、空输入、超长不缓冲）以及 `runJSONLPipeline` 的集成单测（N/N+1 边界、CRLF 边界、空白行先查长度、skip 超长恢复、stop 保留已输出）。

**`test/cases/search.bats`**（新增 10 个）：字节边界、CRLF 排除、空白行先查长度、skip 丢弃超长行恢复、非法 N（0/超上限/非整数）退出 1、旧模式显式 `--on-error`/`--max-record-bytes` 用法错误退出 1。

## 验证结果

- `go test ./...` → `ok`，退出 0。
- `go test -coverprofile=coverage.out ./...` → `coverage: 50.8% of statements`，退出 0。
  - JSONL 核心：`runJSONLReader` 97.1%、`isBlankLine` 100%、`evalJSONLLine` 100%、`discardJSONLLine` 83.3%、`writeAll` 83.3%、`runJSONLPipeline` 83.3%、`readJSONLLine` 80.0%；`main`/`runMainAndExit`/`errMsg`/`runMain`/`runJSONL`/`validOnError` 为 0%（CLI 入口依赖 `cli.Context`/`os.Stdin`/`os.Stdout`，由 bats 在 CLI 层覆盖，不计入 Go 覆盖率）。
- bats CLI 用例：`37 tests, 36 ok, 1 skipped`（skipped 为既有「大数非科学计数法」），退出 0。
- JMESPath 合规测试（旧模式回归）：`OK`。
- `gofmt -l` 干净、`go vet ./...` 通过、`go test -race -run 'TestJSONL|TestReadJSONLLine' ./...` 通过。

## 备注

- 覆盖率是实测值，未设阈值。
- `jp_test.go` 为新增未跟踪文件，`coverage.out` 为覆盖命令产物（未跟踪），`./jp` 已被 `.gitignore` 忽略。
- 本轮未使用参考别名表；`--on-error`/`--max-record-bytes` 在 `--ast` 调试模式下仍会短路（该模式不读输入、不属于「旧模式」的 JSON 处理路径），非 `--jsonl` 的常规模式才触发用法错误。