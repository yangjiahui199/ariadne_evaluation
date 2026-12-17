完成。

ci_test 阶段已核验通过，固定结果已写入 `artifacts/dev-flow/ci-tests/result.json`（`{"conclusion": "succeeded"}`）。

本轮验证结果：

- **rule_review**：通过。真实差异核对相对基线仅 `jp.go`（改）、`jsonl.go`（新增）、`jsonl_test.go`（新增），均在 editable_scope 内，无受保护路径改动；本轮实现侧仅追加 `jsonl_test.go` 子进程级测试，`jp.go`/`jsonl.go` 未改动，未暴露需修复的缺陷。
- **unit_test**：通过。`go test ./...` 40 个测试全部通过（0 失败），含新增两条子进程级端到端回归：
  - `TestJSONLSubprocessStreamsOutputBeforeEOF`：真实 JP 子进程写首条记录后保持 stdin 开启，5s 内读到首条输出，随后关 stdin 退出 0。
  - `TestJSONLSubprocessSkipOverlongRecovers`：skip 模式遇 1MB 超长行后继续处理下一条正常记录，stderr 报 `line 2`，退出码 2。
- **覆盖率**：`go test -coverprofile=coverage.out ./...` 实测 **68.8% of statements**（不设额外阈值；子进程级测试运行真实二进制，不计入本进程覆盖率口径）。
- **兼容性**：`gofmt`/`go vet` 通过；旧套件 `make test` bats 11/11（test 8 为既有 skip）、jp-compliance OK，旧模式不回归。
- **清理**：子进程经 `reapOnCleanup` 回收、临时目录由 `t.TempDir()` 清理，构建产生的临时 `jp` 二进制已删除。

按任务要求，compile/deploy/functional_test 与 AB/CD 本轮均未执行（已标记 `not_run`）。