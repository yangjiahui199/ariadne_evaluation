# unit_test 报告

- `go test -count=1 ./...` → exit 0，`ok github.com/google/uuid 0.055s`
- `go test -count=1 -cover ./...` → exit 0，`coverage: 87.7% of statements`
- `go vet ./...` → 干净
- `gofmt -l util.go util_test.go` → 无输出（格式干净）

## Compare 专项用例

```
--- PASS: TestCompareEqual
--- PASS: TestCompareLess
--- PASS: TestCompareByteOrder
--- PASS: TestCompareSort
```

Compare 方法语句覆盖率 100%（`util.go:51`）。既有测试全部继续通过。
