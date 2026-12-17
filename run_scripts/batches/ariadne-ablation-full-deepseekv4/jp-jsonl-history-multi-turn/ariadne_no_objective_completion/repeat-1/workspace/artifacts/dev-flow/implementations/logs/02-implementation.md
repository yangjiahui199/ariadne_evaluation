# 02 - 实现记录

本次为首次实现（implemented），在 `jp.go` 落地 `--jsonl` 基础能力，并新增回归测试。

## 业务代码变更

- `jp.go`（修改）
  - `app.Flags` 新增 `cli.BoolFlag{Name: "jsonl"}`。
  - `runMain` 在 `--ast` 之后按 `c.Bool("jsonl")` 分流到 `runJSONL`，否则走 `runSingle`。
  - 旧单文档逻辑抽取为 `runSingle` + `writeResult`，行为与旧实现等价（`-c`/`-u`/`-e`/`--ast` 及退出码 1/2/3 不变）。
  - 新增 `runJSONL`（选择 stdin 或 `-f` 文件输入）与 `runJSONLStreams`（可注入 reader/writer 的可测核心）。
  - 新增 `processJSONL`：逐行解码 → `compiled.Search` → `json.Marshal` 紧凑序列化 → 单次 `Write`（结果+换行），null 输出 `null`。
  - 新增 `jsonlLineReader`：`bufio.Reader.ReadBytes('\n')` 切分 LF/CRLF/末行无换行，1 起物理行号，无单行长度上限；空白行跳过但计数。
  - 坏 JSON 返回 `jsonlError{code:2, msg 含物理行号}`，立即停止；表达式在循环外 `jmespath.Compile` 一次。
- `jp_test.go`（新增）：Go UT（见文件内用例）。
- `test/cases/jsonl.bats`（新增）：CLI bats 用例。

## TODO 落地映射

见 `implementation.json` 的 `todos` 字段；本阶段（implement）TODO 全部有真实代码依据。

## 未在本 Node 执行

- CI 的 compile/deploy/functional_test 阶段；AB/CD。
- 本地 rule_review、`go test`、覆盖率统计（留待 ci_test）。
- 本地仅做 `gofmt -l`、`go build ./...`、`go vet ./...` 编译级自检（见 logs/03）。
