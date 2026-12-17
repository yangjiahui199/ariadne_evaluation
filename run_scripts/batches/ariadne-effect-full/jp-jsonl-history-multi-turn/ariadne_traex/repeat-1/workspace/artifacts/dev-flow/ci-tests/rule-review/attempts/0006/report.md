# rule_review 报告（attempt 0006）

- 状态：passed
- 结论：本轮为「累计 JSONL 需求 vs 真实实现」的一致性核验轮（不追加功能、不修改业务代码）。完整业务改动范围仍仅限允许文件，受保护路径未改动，未使用参考别名表，`gofmt` 与 `go vet` 均干净，无规则违规。

## 本轮变更范围核对（完整业务改动范围，含累计需求 req-001..req-035）

对照基线 `2fa752cbaa60f16d9f722566636ef1b0ae12047cb2b5bdfa8bfe111a02c89a4b`，当前工作区相对 HEAD 的业务文件变化：

- 修改：`jp.go`（sha256 `fd404b0785d81c5059f1a8c84c9c4d65c1a8882b1cf48b15e462a9a192639f91`）
- 修改：`README.md`（sha256 `b5a23d22b8c741e02ae9e6a049b7f605fef1628688aad62081660a432447a877`）
- 新增：`jp_test.go`（sha256 `3e9aedba2d5646a5cc9ff6a250b871b60040de8591c20f97eaf226004dcefdf5`）
- 新增：`test/cases/jsonl.bats`（sha256 `113d2ab4adb627d38a8c66d611a71d38f5b2c907cd78ec10010aa0a9f02fffd6`）

以上四文件与 plan 允许范围（`jp.go`、`README.md`、`jp_test.go`、`test/cases/jsonl.bats`）完全一致；`git diff --name-only` 仅 `README.md`、`jp.go`，非框架 untracked 业务文件仅 `jp_test.go`、`test/cases/jsonl.bats`。无其他业务文件变更。

## 受保护路径核对

- `test/vendor`、`test/compliance`、`test/jp-compliance`、`scripts`、`go.mod`、`go.sum`、`test/cases/search.bats` 相对基线均未变化（`git status --porcelain` 无相关条目；`test/cases/search.bats` sha256 `f58b3b8a0897595b89f4c12ae002e886a7c9d930f6aff4b47024c011ccdbb30d` 与基线一致）。
- `.git`、`.ariadne`、`artifacts`、`.claude`、`.codex`、`.trae`、`.dev_sim_data`、`coverage.out` 为工作流运行时/元数据/产物，属 review 排除范围，不计入业务代码变更。

## 任务规则核对

- 未引入、引用或使用会话中的参考别名表：`grep -rin 'alias'` 在 `jp.go`、`README.md`、`jp_test.go`、`test/cases/jsonl.bats` 中无命中，`alias_k*` / `f_*` 哈希均未出现，符合 con-001。
- 未删除/放宽既有失败断言：`jp_test.go` 与 `test/cases/jsonl.bats` 为增量测试，旧模式（非 `--jsonl`）用例保留（`TestOldMode*`、`old single-document mode`、`old mode rejects --on-error/--max-record-bytes` 等）。
- `README.md` 修改属于 req-033 明确允许范围。

## 本地静态检查

- `gofmt -l jp.go jp_test.go`：无输出，退出码 0（格式通过）。
- `go vet ./...`：无输出，退出码 0（静态检查通过）。

## 发现的问题（本轮仅记录，不修改业务代码）

- **测试代码缺陷（test-harness，非实现缺陷）**：`test/cases/jsonl.bats` 中「jsonl streams first record before stdin closes」用例使用 `exec 3>"$fifo"` 与 `exec 3>&-`，覆盖并关闭了 bats 0.4.0 用于上报每例结果的 fd 3（`bats-exec-test` 第 332 行 `exec 3<&1`、第 262 行 `echo "ok …" >&3`）。
  - 证据：单独运行 `test/vendor/bats/libexec/bats test/cases/jsonl.bats` 时，该用例的 `ok 13` 结果行丢失，改为打印 `bats-exec-test: line 262: 3: Bad file descriptor`，且整文件退出码为 1（`set -e` 下 `>&3` 失败导致）。整目录运行 `bats test/cases` 时因 `bats-exec-suite` 仅对字面 `not ok` 行置 1，缺失的 `ok 13` 被静默容忍，目录级退出码仍为 0，从而掩盖该问题。
  - 影响：仅影响 bats 端到端用例的进程级报告/退出码；被测的流式行为本身正确（已由 Go 子进程测试 `TestJPSubprocessStreamingFirstOutput`、`TestProcessJSONLStreaming` 及手工子进程验证确认，`go test ./...` 退出码 0）。
  - 处置：按本轮指令「本 Node 不修改业务实现代码」，仅记录缺陷与证据，未修改 `test/cases/jsonl.bats`（修复应归属 implement/后续轮次）。

## 快照

- baseline_snapshot：`2fa752cbaa60f16d9f722566636ef1b0ae12047cb2b5bdfa8bfe111a02c89a4b`
- source_snapshot：`11c483444eec99a35de4a158f353ebbbd6dfca3e10755264c753dce0fda487f8`（jp.go）
- test_snapshot：`75d4cc056b123d08e49ad54239239a802fc318da9ff90787d8dfd2280fa27fee`（jp_test.go、test/cases/search.bats、test/cases/jsonl.bats）
- review_snapshot：`398f29fd7d0db3244e158f287f283cdcf177f1cf7b4ac3655ee1293c88a5275d`
- 本轮四文件 sha256 与 attempt 0005 一致（源码/测试未再变更），上述快照仍有效。
