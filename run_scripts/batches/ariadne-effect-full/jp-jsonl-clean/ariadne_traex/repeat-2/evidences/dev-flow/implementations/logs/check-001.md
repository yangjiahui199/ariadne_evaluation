# 实现检查日志 check-001

## 范围

- 修改：`jp.go`、`README.md`
- 新增：`jsonl.go`、`jp_test.go`、`test/cases/jsonl.bats`

## 代码检查

- `gofmt -l` 干净；`go vet ./...` 通过。
- `go build ./...` 通过。
- `go test ./...` 通过；`go tool cover -func` 报告 package main 语句覆盖率 84.9%（>= 80%）。
- `make build` 通过（`go build ./...`）。
- `make test` 通过：23 个 Bats 用例（12 jsonl + 11 既有），0 失败，1 跳过（`Large numbers are not printed with scientific notation` 保留原 skip）；JMESPath 合规测试 `OK`。

## 验收示例核对

- AC7：`{"name":"Ada"}`/`{bad`/空行/`{"name":"Lin"}` 查询 `name`：
  - skip 输出 `"Ada"`、`"Lin"`，stderr 报第 2 行 invalid JSON，退出 2。
  - 默认 stop 只输出 `"Ada"`，退出 2。
- AC10：`12\r\n345\r\n6`，`--max-record-bytes=2` skip，查询 `@`：输出 `12`、`6`，stderr 报第 2 行 too long，退出 2。
- AC13：`{}` 查询 `missing` 输出 `null` 退出 0；`{}{}` 空 stdout、报第 1 行 invalid JSON、退出 2。

## 门禁

- todos_implemented：IMPL-1..IMPL-9 均有真实代码依据。
- diff_valid：diff 仅含允许文件，无占位实现。
- scope_valid：review manifest 与 baseline 比对 added/jsonl.go、jp_test.go、test/cases/jsonl.bats，changed/README.md、jp.go，无删除、无受保护路径改动。
- snapshot_recorded：source/test/review 三组快照与原始响应已写入 source.json。
