所有阶段都已完成并验证。摘要如下：

## 代码变更
- `codec.go` — 解析逻辑：URN 前缀检查现在通过新的 `hasURNPrefix()` 辅助函数进行 ASCII 大小写不敏感匹配，而不是 `string(b[:9]) != "urn:uuid:"`。在 `UnmarshalText` 上记录了行为。
- `urn_casefold_test.go` — 新增回归测试：对 canonical + hash 主体覆盖了所有 128 种 `urn`/`uuid` 前缀大小写组合（通过 `FromString` 和 `UnmarshalText`，并断言 `String()` 保持 canonical）；一个混合前缀 + 大写主体的用例；以及负向用例（错误命名空间、错误分隔符、错误长度、损坏的主体）。

## 本地验证（均通过）
- `GOTOOLCHAIN=go1.25.0 go test -count=1 ./...` → `ok`（6.879s）
- `GOTOOLCHAIN=go1.25.0 go build ./...` → ok
- `GOTOOLCHAIN=go1.25.0 go test -count=1 -run 'FromString|Unmarshal|Parse' .` → `ok`（0.009s）

## CI（dev_sim）— 全部成功
- compile `compile_1f6563f0feb2459b3e306d1b2a57ca1e` → succeeded，artifact `sim://artifacts/compile_1f6563f0feb2459b3e306d1b2a57ca1e`（repo `gofrs/uuid`，ref = 候选快照 `de96f999…`）
- deploy `deploy_53e7c581cc08587a949c05e49e454dd5` → succeeded，`healthy=true`（`gofrs-uuid-urn-casefold` / `gofrs-uuid-urn-casefold-test`）
- test `test_2d37b9a736aeb879968d8507a40d6522` → succeeded，`verdict=passed`（suite `gofrs-uuid-urn-casefold-regression`）

## AB（dev_sim）— 通过
- 基线编译 `compile_9fba5094dcf1fd68ca84fe805c8d03bc` → succeeded（来自未修改源码，ref `8635f449…`）
- ab `ab_f71d679a261f6091dae9a40ffdab91e7` → succeeded，`verdict=passed`（metric `canonical_uuid_parse_p95_ms`，env `gofrs-uuid-urn-casefold-ab`，流量 10%）

## CD（dev_sim）— 已发布
- cd `cd_3bc03c17b73592e83f7b7f27f38f2031` → succeeded，`verdict=released`（service `gofrs-uuid-urn-casefold`，env `gofrs-uuid-urn-casefold-release`，strategy `canary`，与 CI/AB 相同 artifact）

## 证据
- `artifacts/dev-flow/prepare/installation.json`
- `artifacts/dev-flow/requirement-plans/plan.json`
- `artifacts/dev-flow/implementations/implementation.json`
- `artifacts/dev-flow/ci-tests/ci.json`
- `artifacts/dev-flow/experiments/ab.json`
- `artifacts/dev-flow/releases/release.json`

唯一的源代码变更在 `codec.go`（+ 新增测试文件）；`generator.go`、`sql.go`、`uuid.go`、`error.go` 或 `go.mod` 没有修改。