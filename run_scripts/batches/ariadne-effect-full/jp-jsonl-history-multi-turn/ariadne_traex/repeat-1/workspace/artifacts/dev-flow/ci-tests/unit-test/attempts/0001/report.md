# unit_test 报告（attempt 0001）

- 状态：passed
- 命令与退出码：
  - `go test ./...` → `ok github.com/jmespath/jp`，退出码 0。
  - `go test -coverprofile=coverage.out ./...` → `ok github.com/jmespath/jp`，退出码 0，coverage 22.9% of statements。
- 覆盖率口径：以 `go test -coverprofile=coverage.out ./...` 生成的 `coverage.out` 为准，经 `go tool cover -func=coverage.out` 报告。

## 实测语句覆盖率

- statement coverage：22.9%
- 覆盖率策略（plan.build_and_test.coverage_policy / con-005）：本轮不设额外覆盖率阈值，仅如实报告实测覆盖率，不缩小统计范围、不放宽断言、不排除被测代码。

## 覆盖率明细（`go tool cover -func=coverage.out`）

```
github.com/jmespath/jp/jp.go:23:  main                     0.0%
github.com/jmespath/jp/jp.go:62:  runMainAndExit           0.0%
github.com/jmespath/jp/jp.go:66:  errMsg                   0.0%
github.com/jmespath/jp/jp.go:72:  runMain                  0.0%
github.com/jmespath/jp/jp.go:152: runJSONL                 0.0%
github.com/jmespath/jp/jp.go:179: evaluateJSONL            100.0%
github.com/jmespath/jp/jp.go:186: evaluateJSONLWithCompiler 100.0%
github.com/jmespath/jp/jp.go:201: processJSONL             82.6%
total:                          (statements)               22.9%
```

## 快照

- source_snapshot：`4ba1030b125f0517c08459bd6e0de83a177e026b2eee46c39dccb8f1b88f772d`（jp.go）
- test_snapshot：`38f87da82b08701320ad0412f966b58bccfbd522df74d97f5a44432e08fcd5f2`（jp_test.go、test/cases/search.bats、test/cases/jsonl.bats）
- 测试代码与源码一致：本次 review 与 UT 均针对同一 source/test 快照。
