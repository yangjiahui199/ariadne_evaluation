# implement 执行日志

- 时间：2026-11-27T18:19:57Z ~ 2026-11-27T18:29:41Z（UTC）
- 结论：succeeded（实现完成，待 CI 验证）

## 前置核验

- 安装前置：`artifacts/dev-flow/prepare/installation.json` succeeded，`cli.snapshot_supported=true`，dev_sim 0.2.9 可用。
- 需求计划：`artifacts/dev-flow/requirement-plans/result.json` succeeded，plan.json 门禁通过，TODO-IMP-1/2/3 为本次实现范围。

## 改动范围（符合约束）

- 修改：`jp.go`、`README.md`
- 新增：`jsonl.go`、`jp_test.go`、`test/cases/jsonl.bats`
- 未改动：go.mod、go.sum、Makefile、scripts/、test/cases/search.bats、test/compliance/、test/vendor/、test/jp-compliance
- 未替换 JMESPath 实现，未新增第三方依赖。

## 实现要点

1. `jp.go`：新增 `--jsonl`（Bool）、`--on-error`（String，默认 stop）、`--max-record-bytes`（Int，默认 10485776）三个 flag；runMain 中完成 jsonl 模式校验（on-error 取值、max-record-bytes 1..67108864、与 --ast/-u/JP_UNQUOTED 冲突）、非 jsonl 时显式传 on-error/max-record-bytes 返回 1；旧模式逻辑保持不变。
2. `jsonl.go`：`runJSONL` 单次 `jmespath.Compile` 后交给 `runJSONLStream` 流式处理；`readRecordLine`/`stripLineTerminator` 支持 LF/CRLF/末行无换行；`discardRecord` 以有界内存丢弃超长行；`decodeRecord`/`ensureEndOfJSON` 保证每非空行恰好一个 JSON 值；`isBlankLine` 跳过纯空白行；坏行经 `reportBadLine` 写入 stderr（含物理行号与类别）；退出码 0/1/2/3。
3. 测试：`jp_test.go` 覆盖 EOF 前输出（io.Pipe）、超长行后恢复、流读写失败（failingReader/failingWriter）、旧模式回归、四个验收示例与退出码映射；`test/cases/jsonl.bats` 覆盖 CLI 层逐行输入、CRLF/末行无换行、null 输出、skip/stop、超长行、冲突与选项错误。

## 本地验收结果

- `go build ./...`：exit 0
- `go vet ./...`：干净
- `go test -race ./...`：ok
- `go test -cover ./...`：87.2% of statements（≥80%）
- `make build`：exit 0
- `make test`：exit 0；27 个 Bats 用例（16 新增 + 11 既有），1 个原跳过项保留；JMESPath 合规测试 OK

## 快照

- 改动前 review 基线：2fa752cb…a89a4b（41 项）
- source_snapshot：17aa96e6…cd96957（10 项）
- test_snapshot：c01689b1…71e0a41（26 项）
- review_snapshot：c12ef8ad…6ba7b（44 项）

## 后续

- CI/AB/CD 属于后续 Node，未在本 Node 标记完成。
