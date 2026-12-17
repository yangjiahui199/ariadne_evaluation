完成。

ci_test 阶段五个子阶段全部通过并已发布固定结果 `{"conclusion": "succeeded"}`：

- **rule_review**：仅 `codec.go` 解析部分（+22/-1）与新增 `urn_case_test.go`，受保护路径无改动；gofmt、go vet 通过。
- **unit_test**：`GOTOOLCHAIN=go1.25.0 go test -count=1 ./...` 退出码 0，实测 statement 覆盖率 99.7%。
- **compile**：本地 `go build ./...` 通过；dev_sim compile 成功，artifact `sim://artifacts/compile_8b177bf454f3dcf6f217ebb59fa95bb3`（ref=source_snapshot `4bd1f98…`）。
- **deploy**：dev_sim deploy 成功，`healthy=true`，env `gofrs-uuid-urn-casefold-test`，service `gofrs-uuid-urn-casefold`。
- **functional_test**：dev_sim test 成功，`verdict=passed`，suite `gofrs-uuid-urn-casefold-regression`。

业务产物（`ci.json`、`gate.json`、五个 attempts 证据、`results.jsonl`）已落盘，固定结果已原子写入 `artifacts/dev-flow/ci-tests/result.json`。