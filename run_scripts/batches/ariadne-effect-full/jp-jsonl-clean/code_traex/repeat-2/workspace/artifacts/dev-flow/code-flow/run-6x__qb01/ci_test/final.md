完成

CI 五阶段全部通过，已写入固定结果文件 `artifacts/dev-flow/ci-tests/result.json`：

```json
{"conclusion": "succeeded"}
```

本次 ci_test 执行摘要（证据已保存到 `artifacts/dev-flow/ci-tests/`）：

| 子阶段 | 结果 | 证据 |
| --- | --- | --- |
| rule_review | passed | 变更仅限允许文件：改 `jp.go`/`README.md`，新增 `jsonl.go`/`jp_test.go`/`test/cases/jsonl.bats`；无禁止文件、无新依赖、未替换 JMESPath |
| unit_test | passed | `go test` 退出 0，语句覆盖率 89.5%（≥80%）；`go vet` 通过 |
| compile | passed | `make build` 退出 0；dev_sim compile 成功，artifact `sim://artifacts/compile_c536179415fdb985fa5f71500b58258d`（ref=source_snapshot） |
| deploy | passed | dev_sim deploy 成功，`jp-cli`@`ci`，healthy=true |
| functional_test | passed | `make test` 退出 0（24 bats + JMESPath 合规 OK）；dev_sim test verdict=passed |

五项子阶段与 artifact_alignment 门禁全部 passed，`invalidated_nodes` 记为 `["ab_validate","cd_release"]`（代码/产物变更使后续 AB/CD 旧证据失效，交由后续 Node 执行）。