# unit_test 报告（attempt 0008）

本轮为完整 CI（REQ-6/AC-14/AC-15）的 UT 子阶段，对当前候选重新执行 UT 与覆盖率。

## 命令与结果

- `go test -count=1 ./...` → exit 0，`ok github.com/google/uuid`
- `go build ./...` → exit 0
- `go test -count=1 ./...` → exit 0，`ok github.com/google/uuid`（AC-5 第二次 test）
- `go test -count=1 -coverprofile=coverage.out -covermode=atomic ./...` → exit 0，`coverage: 87.7% of statements`
- `go vet ./...` → exit 0（干净）
- `gofmt -l util.go util_test.go` → 无输出（exit 0）

## 覆盖率

- 总覆盖率：87.7% statements
- `Compare`（`util.go:70`）：100.0% 语句覆盖
- `xtob`（`util.go:40`）：100.0%
- 计划未给定覆盖率阈值，按实测口径报告真实覆盖率。

## 回归覆盖（REQ-1/REQ-3/REQ-4）

util_test.go 的 13 个 TestCompare 用例（含 REQ-4 五场景回归 TestCompareRegression）全部 PASS，覆盖相等、小于、大于、排序、首个不同字节决定结果、末字节参与比较、无符号字节比较（0x80>0x7f）、非版本位/时间排序、反对称、可传递、不修改输入、排序后元素值不变、String() 表示不变。不 `t.Skip`、不放宽断言、不使用真实外部服务。

## 快照绑定

- source_snapshot：`af8b538d6a24cc7125e1713dd0776895fe1a8a4849a0629df9f336c0c453ec07`
- test_snapshot：`e26de7be4be9104010865cdf2ca5ef7692166969dcbcadeadc8606d55f004b16`
- 均与本轮实时 `dev_sim snapshot` 计算一致。
