本轮已完成。以下是结果报告。

## 实现（`jp.go`）

- 新增 `--on-error` StringFlag，默认值 `stop`（`jp.go:34-38`）。
- `runJSONL`（`jp.go:152-181`）：
  - 先校验 `--on-error` 值，非 `stop`/`skip` 时打印错误并**退出 1**（`validOnError` 见 `jp.go:184-186`）；
  - 表达式仍 `jmespath.Compile` **只编译一次**；
  - 校验/编译/打开文件失败沿用旧行为（`errMsg` → 退出 1）。
- `processJSONL`（`jp.go:204-279`）改为返回退出码并接收 `errW`（stderr）：
  - 记录级错误（坏 JSON、同一行多个 JSON 值、尾随垃圾、单条求值错误）统一在 stderr 报 `... on line %d ...` 物理行号；
  - `stop`：立即停止并**退出 2**，已输出的内容保留（逐条写出，不缓冲）；
  - `skip`：跳过错误记录继续处理，只要有记录错误最终**退出 2**；
  - 流读/写错误始终立即停止并**退出 3**；
  - 无错误**退出 0**。
- `parseJSONLine`（`jp.go:283-296`）：用单行 `json.Decoder` 区分「坏 JSON / 多个 JSON 值 / 尾随垃圾」。
- 保留此前所有 JSONL 基础能力（顺序、null、空白行跳过且计物理行号、LF/CRLF/末行无换行、空输入退出 0、流式即时输出）。

## 回归测试

- `main_test.go`（Go 单测）新增/改写：stop/skip 退出码、多个 JSON 值、尾随垃圾、求值错误行号、skip 跳过继续、skip 无错退出 0、读错误→3、写错误→3、`validOnError`，并保留原有基础用例与流式用例。
- `test/cases/search.bats` 新增 6 条 CLI 回归（stop 保留前序输出、skip 继续并退出 2、多个值、尾随垃圾、非法 on-error 退出 1 等）。

## 验证结果

| 命令 | 结果 |
|---|---|
| `go vet ./...` | 通过（无输出） |
| `go test ./...` | `ok github.com/jmespath/jp` |
| `go test -coverprofile=coverage.out ./...` | `ok ... coverage: 40.7% of statements` |
| `test/vendor/bats/libexec/bats test/cases` | 20 条：19 通过、1 跳过，全部通过（含新增 6 条） |
| `test/jp-compliance -d test/compliance/ -e ./jp` | `OK`（旧模式合规套件通过） |

手工端到端复核亦符合预期：stop 在空白行后坏 JSON 报 `line 4` 且退出 2、skip 继续输出并退出 2、多个值/尾随垃圾/求值错误均报行号退出 2、非法 `--on-error=bogus` 退出 1、无错退出 0。

## 实测覆盖率（不设阈值，如实报告）

`go test -coverprofile=coverage.out ./...` 报告 **总语句覆盖率 40.7%**。明细：

- `processJSONL`：87.5%
- `parseJSONLine`：100%
- `readLine`：100%
- `validOnError`：100%
- `main` / `runMainAndExit` / `errMsg` / `runMain` / `runJSONL`：0%（CLI 装配层，依赖 `cli.Context` 与真实 stdin/stdout，由 bats 集成测试覆盖）

工作区改动：`jp.go`、`test/cases/search.bats` 已修改；新增 `main_test.go`、`coverage.out`（覆盖率产物，未提交）。