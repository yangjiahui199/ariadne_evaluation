本轮已完成。结果如下。

## 实现（`jp.go` 的 `runMain`）

重构了表达式入口与标志组合校验，旧模式路径保持不变：

- 表达式入口：`hasExprFile`（`-e/--expr-file` 非空）与 `hasPositional`（有位置参数）二者并存 → 用法错误退出 1；只有文件则读文件，只有位置参数则取 `c.Args()[0]`，都没有 → 退出 1。顺带修掉了原先「先赋值后判错」的读文件顺序。
- `--jsonl` 组合校验：
  - `--jsonl` + `--ast` → 用法错误退出 1；
  - `--jsonl` + 实际开启的 `--unquoted`（用 `c.Bool("unquoted")` 取生效值，`--unquoted=false` 为 false，不触发）→ 用法错误退出 1；
  - 非 `--jsonl` 显式传 `--on-error`/`--max-record-bytes` → 用法错误退出 1（保留上一轮行为）。
- 表达式语法错误在 `--ast`（`Parse`）、`--jsonl`（`Compile`）、旧模式（`Search`）三条路径均已按 `errMsg` 退出 1（保留）。
- 旧 CLI 行为不变：`--ast`、`--unquoted` 在旧模式单独使用仍正常。

## README 更新

新增「JSON Lines Mode (`--jsonl`)」章节，明确：输入方式（stdin / `-f/--filename`）、表达式入口（位置参数或 `-e/--expr-file`，二选一）、流式输出、空白行跳过但计物理行号、LF/CRLF/末行无换行、`--max-record-bytes=N` 字节长度限制（不含换行、N 允许 / N+1 报错、空白行同样先查长度、超长有界丢弃）、`--on-error=stop|skip` 策略，以及退出码 `0=成功 / 1=用法或表达式错误 / 2=记录错误 / 3=流读写错误`。

## 测试

- `jp_subprocess_test.go`：新增 `runJP` 辅助函数（真实二进制 + 超时 + 捕获 stdout/stderr/退出码）及 5 个用例：位置/`-e` 两种表达式入口、两者并存退出 1、`--ast`/`--unquoted` 与 `--jsonl` 组合退出 1、`--unquoted=false` 放行、`--jsonl` 表达式语法错误退出 1、旧模式 `--unquoted`/`--ast` 行为不变。
- `test/cases/jsonl.bats`：新增 6 个 CLI 用例（`-e` 可用、两者并存、`--ast`/`--unquoted` 拒绝、`--unquoted=false` 放行、语法错误退出 1）。

## 本地 review 与验证

- `gofmt -l`、`go vet ./...` 干净；`go build ./...` 通过。
- `go test ./...`：**ok，40 个 Go 测试全部通过**（原 35 + 新增 5）。
- `go test -coverprofile=coverage.out ./...`：**ok，实测覆盖率 45.4%（statements）**（较上轮 47.5% 略降，因 `runMain` 新增组合校验语句主要经子进程路径执行，不进入进程内覆盖统计）。
- `make test`（bats 34 例 + JMESPath compliance）：全通过。

## 说明

- 本轮未执行 CI 的编译/部署/功能测试阶段，也未执行 AB、CD；未使用参考别名表。
- `coverage.out` 为生成产物（未跟踪）。