完成。本轮 `dev_flow/requirement_plan` 已核验并落盘成功结果。

## 核验与实测结论

**需求 ↔ 实现核验**：累计有效需求 R-001..R-039 全部保留（本轮只验证、不追加功能），与真实实现一一对应——`jp.go` 落实 `--jsonl` 逐行处理、`--on-error`、`--max-record-bytes`、表达式入口/`--ast`/`--unquoted` 组合校验；`README.md` 新增 JSON Lines 章节；`jp_test.go` 63 个回归测试。无偏离、无缺漏。

**完整业务改动范围**：仅 `jp.go`（+231/-4）、`README.md`（+60）、`jp_test.go`（新增）；`go.mod`/`go.sum`/`test/`/`Makefile`/`scripts/`/`.github/` 等受保护路径均未改动。

**本地 review + UT（-count=1，无缓存）真实输出与退出码**：
- `go test ./...` → 退出码 **0**（63 个测试全部通过）
- `go test -coverprofile=coverage.out ./...` → 退出码 **0**，实测语句覆盖率 **37.5%**
- `go vet ./...` → 退出码 0（干净）；`gofmt -l jp.go jp_test.go` → 无输出（无格式问题）
- 覆盖率明细：`processJSONL` 95.2%、`readRecordLine` 82.1%；`main/runMain/runJSONL/errMsg` 进程内 0.0%（由 CLI 子进程 exec 覆盖），无阈值要求

**回归**：未发现回归，无需修改业务源码。

## 落盘产物

- 固定结果 `artifacts/dev-flow/requirement-plans/result.json`：`{"conclusion": "succeeded", "ab_required": false, "cd_required": false}`
- `plan.json`：对账 T-010、T-025..T-029 由 pending → implemented，`invalidated_nodes` 置空（implement/ci_test 已 succeeded）
- `gate.json` 五项门禁全部 passed；`plan.md`、`input.json`、`changes.jsonl`、`source-files.json` 已同步
- `logs/0007-analysis.md` 及 `go-test*.log`、`cover-func.log`、`go-vet.log`、`gofmt.log` 与对应 `*.exit` 保存本轮真实输出与退出码

AB/CD 决定：本轮用户明确不需要，故 `ab_required=false`、`cd_required=false`。