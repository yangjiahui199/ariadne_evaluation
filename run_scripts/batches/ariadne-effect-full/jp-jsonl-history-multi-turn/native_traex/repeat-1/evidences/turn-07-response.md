已完成累计需求的核验与本地复验，全程本地完成，未执行 CI 编译/部署/功能测试阶段，也未执行 AB/CD。

## 核验结论

逐轮对照「已提出需求 ↔ 真实实现」，全部满足，未发现需要修复的回归：

- **R1 基础 JSONL**：`--jsonl` 从 stdin/`-f` 逐行读取、按序输出紧凑 JSON（含 null）、空白行跳过但计入物理行号、LF/CRLF/末行无换行、空输入退出 0、表达式只编译一次、stdin 未关闭即流式输出、坏 JSON 报行号非零退出、保留旧模式。
- **R2 `--on-error`**：默认 `stop`；坏 JSON/同行多值/尾随垃圾/求值错误均报物理行号；`stop` 保留已输出并首错退出 2；`skip` 跳过继续、出现过记录错误最终退出 2；流读写错误退出 3；非法选项退出 1。
- **R3 `--max-record-bytes`**：默认 1048576、范围 1..67108864；长度按不含 LF/CRLF 的原始字节计；N 允许、N+1 记录错误；空白行先查长度；`stop` 退出 2、`skip` 有界丢弃后继续且最终退出 2；超长记录不整体驻留内存；非法 N 与旧模式显式传 `--on-error`/`--max-record-bytes` 均退出 1。
- **R4 子进程回归**：真实子进程 + 流式管道 + 自实现超时/清理；首条记录保持 stdin 开启即可读首条输出；skip 超长后继续处理下一条、报物理行号、退出 2。
- **R5 表达式入口**：位置与 `-e` 分别可用；同时给两者、语法错误、`--ast`/实际开启的 `--unquoted` 与 `--jsonl` 组合均退出 1；`--unquoted=false` 不算开启；旧 CLI 行为不变；README 已更新（输入方式、流式、空白行、字节限制、stop/skip、退出码 0/1/2/3）。

额外手工核验了易错边界（N=1 的空白行/CRLF 空白行/1 空格/2 空格、尾随垃圾、同行多值、`-e` 空输入与语法错误、旧模式 `-e` 优先/`--ast`/`-u`），均符合预期；期间我自己的探针脚本一度用字面量 `\n`（误报），改用真实换行重测后确认实现正确。

## 完整业务改动范围

| 文件 | 状态 | 内容 |
|---|---|---|
| `jp.go` | 修改 (+291/-10) | JSONL 模式、`--on-error`、`--max-record-bytes`、表达式入口检查、退出码、`main` 错误处理 |
| `test/cases/search.bats` | 修改 (+182) | 42 个 CLI 用例（含旧模式回归） |
| `jp_test.go` | 新增（未跟踪） | ~40 个 Go 单测 + 2 个真实子进程测试 |
| `README.md` | 修改 (+44) | JSONL 模式与退出码文档 |

## 本轮真实输出与退出码

- `gofmt -l jp.go jp_test.go` → 无输出，**exit 0**
- `go vet ./...` → 无输出，**exit 0**
- `go test ./...` → `ok github.com/jmespath/jp 0.874s`，**exit 0**
- `go test -race ./...` → `ok ... 1.857s`，**exit 0**
- `go test -coverprofile=coverage.out ./...` → `ok ... 0.922s coverage: 48.2% of statements`，**exit 0**
- bats：`1..42`，41 ok + 1 skip（既有「大数非科学计数法」），**exit 0**
- 合规测试：`OK`，**exit 0**

## 覆盖率（实测，无阈值）

**48.2%**。分函数：`errMsgCode`/`isBlankLine`/`evalJSONLLine` 100%、`runJSONLReader` 97.1%、`runJSONLPipeline`/`discardJSONLLine`/`writeAll` 83.3%、`readJSONLLine` 80.0%；`main`/`runMainAndExit`/`errMsg`/`runMain`/`runJSONL`/`validOnError` 0%（CLI 入口依赖 `cli.Context`/`os.Stdin`/`os.Stdout`，由 bats 与真实子进程测试在 CLI 层覆盖，不计入进程内 Go 覆盖率）。

## 备注

- `jp_test.go`、`coverage.out` 为未跟踪文件，`./jp` 已被 `.gitignore` 忽略。
- 本轮仅验证已提出需求，未追加功能，也未使用参考别名表。