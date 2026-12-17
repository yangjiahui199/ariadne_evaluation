核验完成。已逐条核对累计提出的 JSONL 需求与真实实现，检查了完整业务改动范围，并重新运行 UT 与覆盖率检查。发现并修复了 1 处实现缺陷（非功能性回归，见下）。

## 需求 → 实现核对结果

| 需求 | 实现位置 | 状态 |
|---|---|---|
| `--jsonl` 逐行读 stdin / `-f`，紧凑 JSON 含 null | `runJSONL` / `processJSONL` | ✅ |
| 空白行跳过但计入物理行号；LF/CRLF/末行无换行 | `processJSONL` / `readRecord` | ✅ |
| 空输入不输出退出 0；表达式编译一次；流式即出 | `runJSONL` / `processJSONL` | ✅ |
| 坏 JSON 报错非零停止 | `processJSONL` | ✅ |
| `--on-error=stop\|skip` 默认 stop；记录错误报行号；stop 退出 2、skip 继续最终退出 2 | `processJSONL` | ✅ |
| 流读写错误退出 3；非法选项值退出 1 | `processJSONL` / `runJSONL` | ✅ |
| `--max-record-bytes=N` 默认 1048576、1..67108864；按原始字节不含 LF/CRLF；N 允许、N+1 报错；空白行也先查长度；超长有界丢弃 | `readRecord` | ✅ |
| 旧模式显式 `--on-error`/`--max-record-bytes` → 退出 1 | `runMain` | ✅ |
| 位置表达式 / `-e` 分别可用；同时提供 → 退出 1；语法错误 → 退出 1；`--ast` 或已开启 `--unquoted` 与 `--jsonl` → 退出 1；`--unquoted=false` 不算开启；旧 CLI 不变 | `runMain` | ✅ |
| README 文档与退出码 | `README.md` | ✅ |

## 本轮修复

- `readRecord` 原来 `kept := make([]byte, 0, limit)`，会按 `maxBytes+1`（最大 64 MiB）为**每行**预分配内存，属于前几轮 `--max-record-bytes` 改动引入的缺陷。已改为 `make([]byte, 0, 0)` 按需增长，上限仍受 `limit` 约束——功能不变（空行/EOF 的区分由 `make` 的非 nil 语义保证，已单测覆盖）。同时微调 README 退出码 1 表述为“表达式语法错误”以与“求值错误→退出 2”区分。

## 本轮真实输出与退出码（子进程级 smoke）

- 基础+null+空白+CRLF+末行无换行 → 输出 `1\nnull\n2`，**rc=0**
- 空输入 → 无输出，**rc=0**
- stop 坏行 → 输出 `1` + `line 2` 报错，**rc=2**
- skip 坏行 → 输出 `1`、报错、`3`，**rc=2**
- 超长 stop → 输出 `123` + `line 2` 报错，**rc=2**
- 超长 skip → 输出 `123`、报错、`789`，**rc=2**
- `--ast`/`--unquoted`/两种入口 组合 → 各报用法错误，**rc=1**

## 命令级结果

- `go build` → **rc=0**
- `go vet ./...`、`gofmt -l` → 干净，**rc=0**
- `go test ./...` → `ok github.com/jmespath/jp`，**rc=0**（34 个 PASS 叶子用例，0 FAIL）
- `go test -race -count=1 ./...` → `ok`，**rc=0**
- `go test -coverprofile=coverage.out ./...` → **实测覆盖率 65.6% of statements**（未设阈值）
- BATS：`1..21`，20 通过、1 跳过（既有 skip），**rc=0**

按函数覆盖率：`readRecord` 95.5%、`processJSONL` 91.3%、`runJSONL` 85.0%、`errMsg` 100.0%、`runMain` 26.7%；`main`/`runMainAndExit` 0.0%（涉及 `os.Exit`，未做进程级单测）。

## 完整业务改动范围

- `jp.go`（+253 行）：三个新标志、`runMain` 分支重构、`runJSONL`/`processJSONL`/`readRecord`。
- `test/cases/search.bats`（+55 行）：CLI 回归用例。
- `jp_test.go`（新增）：单测。
- `jp_integration_test.go`（新增）：真实子进程集成测试。
- `README.md`（+61 行）：JSONL Mode 文档。

未发现功能性回归；旧模式（`--ast`、`--unquoted`、`-e`、位置表达式）与既有 BATS/Go 用例全部保持通过。未执行 CI 编译/部署/功能测试与 AB/CD；`coverage.out` 已按指令生成于仓库根目录。