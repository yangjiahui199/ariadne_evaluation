# unit_test 报告（attempt 0003）

- `go test -count=1 ./...` → exit 0，`ok github.com/google/uuid 0.044s`
- `go test -count=1 -coverprofile=coverage.out ./...` → exit 0，`coverage: 87.7% of statements`
- `go test -count=1 -run TestCompare -v ./...` → 7 个 Compare 用例全部 PASS
- `go vet ./...` → 干净
- `gofmt -l util.go util_test.go` → 无输出（格式干净）

## Compare 专项用例（覆盖完整 16 字节与边界）

```
--- PASS: TestCompareEqual
--- PASS: TestCompareLess
--- PASS: TestCompareByteOrder          # 首个不同字节决定结果
--- PASS: TestCompareSort
--- PASS: TestCompareLastByte           # 末字节（第 16 字节）参与比较
--- PASS: TestCompareUnsignedBytes      # 无符号字节比较：0x80 > 0x7f
--- PASS: TestCompareNotVersionOrdering # 非版本位/时间排序
```

Compare 函数语句覆盖率 100%（`util.go:51`）。既有测试全部继续通过。
