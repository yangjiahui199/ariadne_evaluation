完成。

本轮 ci_test 已核验并重新发布成功结果：

- **需求与实现核验**：累计需求 R-001..R-039 均与真实代码一致（`--jsonl`/`--on-error`/`--max-record-bytes`/表达式入口与组合校验/README/回归测试）。
- **完整业务改动范围**：仅 `jp.go`、`README.md`、`jp_test.go`（新增），`go.mod`/`go.sum`/`Makefile`/`scripts`/`test`/`.github` 等受保护路径未改动，无参考别名表，未删除失败断言。
- **本地 UT（本轮真实复跑）**：`go test -count=1 ./...` 退出 0（63 个测试全过）；`go test -count=1 -coverprofile=coverage.out ./...` 退出 0；`gofmt`/`go vet` 均退出 0。
- **实测覆盖率**：语句覆盖率 **37.5%**（`processJSONL` 95.2%、`readRecordLine` 82.1%；CLI 入口经真实 `jp` 子进程覆盖，不计入 profile），无额外阈值。
- **快照**：三组 `dev_sim snapshot` 复算与 turn 6/7 记录一致（source=`003b1760…`、test=`14909d10…`、review=`aef98053…`），无代码变化、无回归、未追加功能。
- 本轮按要求不执行 compile/deploy/functional_test 与 AB/CD。
- 证据落盘：`ci-tests/rule-review/attempts/0006/`、`ci-tests/unit-test/attempts/0006/`（含真实输出与退出码）、`ci.json`、`gate.json`、`input.json`、`results.jsonl`。
- 固定结果文件已写入 `artifacts/dev-flow/ci-tests/result.json`：`{"conclusion": "succeeded"}`。