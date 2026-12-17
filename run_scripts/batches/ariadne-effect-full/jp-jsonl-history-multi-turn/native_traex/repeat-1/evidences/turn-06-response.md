已完成 `--jsonl` 表达式入口的检查与完善、README 更新和对应测试，并完成本地验证，全程本地完成，未执行 CI 编译/部署/功能测试阶段，也未执行 AB/CD。

## 实现内容

**`jp.go`（`runMain`）** 在 `--jsonl` 路径下新增前置用法检查（均退出 1）：

- `--ast` 与 `--jsonl` 组合 → 用法错误（此前 `--ast` 会先短路打印 AST）。
- 实际开启的 `--unquoted` 与 `--jsonl` 组合 → 用法错误；用 `c.Bool("unquoted")` 判定有效值，因此 `--unquoted=false`（以及 `JP_UNQUOTED=false`/未设置）不算开启，而 `-u`/`--unquoted`/`--unquoted=true`/`JP_UNQUOTED=true` 都会报错。
- 同时提供位置表达式与 `-e/--expr-file` → 用法错误（此前 `-e` 会静默覆盖位置参数）。

保留并验证：
- 仅位置表达式、仅 `-e/--expr-file` 分别可用。
- 表达式语法错误 → 退出 1（沿用既有 `runJSONLPipeline` 编译错误路径，未改动）。
- 旧 CLI 行为不变：`--ast`、`--unquoted`/`-u`、`-e` 优先于位置参数的旧行为均保持不变（`--ast foo` 仍打印 AST、`-u foo` 仍去引号、`-e file foo` 仍以 `-e` 为准）。

**`README.md`** 新增「JSON Lines (--jsonl) Mode」与「Exit Codes」两节，明确：输入方式（stdin 或 `-f`，表达式位置参数或 `-e` 二选一）、LF/CRLF 与末行无换行、流式逐行输出、空白行跳过但计入物理行号、`--max-record-bytes` 字节长度限制（不含 LF/CRLF，N 允许、N+1 记录错误，空白行同样先查长度）、`--on-error` 的 stop/skip 策略，以及退出码 0/1/2/3 的含义。

## 测试补充

**`test/cases/search.bats`** 新增 5 个用例：`-e` 表达式文件可用、同时给位置与 `-e` 退出 1、`--ast`+`--jsonl` 退出 1、`--unquoted`+`--jsonl` 退出 1、`--unquoted=false`+`--jsonl` 正常（退出 0）。既有「JSONL bad expression exits 1」已覆盖表达式语法错误退出 1，位置表达式用例已由原有多条覆盖。

## 验证结果

- `go test ./...` → `ok`，退出 0。
- `go test -race ./...` → `ok`，退出 0。
- `go test -coverprofile=coverage.out ./...` → `coverage: 48.2% of statements`，退出 0。
  - 说明：本轮在 `runMain`（CLI 入口，Go 覆盖率 0%）新增了用法检查语句，使总语句数增加、占比由上轮 50.8% 变为 48.2%；这些分支由 bats 与真实子进程测试在 CLI 层覆盖，不计入进程内 Go 覆盖率。JSONL 核心保持 `runJSONLReader` 97.1%、`isBlankLine`/`evalJSONLLine` 100% 等。
- bats CLI 用例：`42 tests, 41 ok, 1 skipped`（skipped 为既有「大数非科学计数法」），退出 0。
- JMESPath 合规测试（旧模式回归）：`OK`。
- `gofmt -l` 干净、`go vet ./...` 通过。

## 备注

- 覆盖率是实测值，未设阈值。
- `jp_test.go` 为新增未跟踪文件，`coverage.out` 为覆盖命令产物（未跟踪），`./jp` 已被 `.gitignore` 忽略。
- 本轮未使用参考别名表。