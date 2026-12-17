已完成 `--on-error=stop|skip` 的实现、回归测试与本地验证。

## 实现内容（`jp.go`）

- 新增 `--on-error` 字符串标志，默认 `stop`（`cli.StringFlag{Value: "stop"}`）。
- `runJSONL` 先校验取值：非 `stop`/`skip` 时输出 `Invalid value for --on-error: ...` 并退出 1。
- `processJSONL` 增加 `onError` 参数，并区分三类错误与退出码：
  - **记录错误**（坏 JSON、同一行多个 JSON 值、尾随垃圾、单条求值错误）→ 均在 stderr 报物理行号：
    - JSON 解析类错误（`json.Unmarshal` 已统一覆盖坏 JSON / 多个值 / 尾随垃圾）：`Error parsing input json on line N: ...`
    - 求值错误：`Error evaluating JMESPath expression on line N: ...`
    - `stop`：保留已输出内容，遇到首个记录错误立即返回 2；`skip`：跳过该记录继续处理，`hadRecordError` 置位，最终返回 2。
  - **流读写错误**：读取失败或 `out.Write` 失败 → 立即返回 3。
  - 无错误 → 返回 0。
- 编译仍只进行一次，旧模式未改动，`-f`/stdin、空白行、LF/CRLF/无换行等既有行为保持。

## 回归测试

- `jp_test.go` 新增/强化：
  - 默认 stop 停于首错（退出码 2，输出保留）
  - 物理行号计数（含空白行）
  - 同一行多个 JSON 值、尾随垃圾 → line 1、退出 2
  - 求值错误 stop / skip
  - `--on-error=skip` 继续处理并最终退出 2
  - 流读错误、流写错误 → 退出 3
  - 非法选项值 → 退出 1
- `test/cases/search.bats` 新增：skip 继续且退出 2、非法选项值退出 1，并把旧用例的坏行断言收紧为退出 2。

## 验证结果

- `gofmt`、`go vet ./...`、`go build` 均通过。
- `go test -count=1 ./...` → `ok github.com/jmespath/jp`（全部 19 个测试 PASS）。
- `go test -coverprofile=coverage.out ./...` → **实测覆盖率 45.5% of statements**（未设阈值）。

按函数细分：`runJSONL` 82.4%、`processJSONL` 90.7%、`errMsg` 100.0%；`main`/`runMainAndExit`/`runMain` 仍为 0.0%（涉及 `os.Exit` 与全局 stdin/stdout，未做进程级单测，因此整体覆盖率为 45.5%）。

- BATS CLI 用例：`1..17`，16 通过、1 跳过（既有 skip），新增 3 项全部通过。

未执行 CI 编译/部署/功能测试与 AB/CD；本轮仅用 `go test` 与本地 bats 验证。`coverage.out` 按指令生成于仓库根目录。