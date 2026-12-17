# unit_test 报告（attempt 0006）

- `go test -count=1 ./...` → exit 0，`ok github.com/google/uuid 0.038s`
- `go test -count=1 -coverprofile=coverage.out -covermode=atomic ./...` → exit 0，`coverage: 87.7% of statements`
- `go test -count=1 -run TestCompare -v ./...` → 13 个 TestCompare 用例（含五场景回归）全部 PASS
- `go vet ./...` → 干净
- `gofmt -l util.go util_test.go` → 无输出（格式干净）

## Compare 专项用例（REQ-1 边界 + REQ-3 排序比较器契约 + REQ-4 五场景回归）

```
--- PASS: TestCompareEqual
--- PASS: TestCompareLess
--- PASS: TestCompareByteOrder               # 首个不同字节决定结果
--- PASS: TestCompareSort
--- PASS: TestCompareLastByte                # 末字节（第 16 字节）参与比较
--- PASS: TestCompareUnsignedBytes           # 无符号字节比较：0x80 > 0x7f
--- PASS: TestCompareNotVersionOrdering      # 非版本位/时间排序
--- PASS: TestCompareAntisymmetry            # 反对称：Compare(a,b) == -Compare(b,a)，a==b 当且仅当 0
--- PASS: TestCompareTransitivity            # 可传递：a<b 且 b<c 蕴含 a<c
--- PASS: TestCompareDoesNotModifyInput      # 比较前后 a、b 16 字节不变
--- PASS: TestCompareSortPreservesElements   # sort.Slice 排序后仅顺序变化、元素值不变
--- PASS: TestCompareStringRepresentationUnchanged  # 比较/排序前后 String() 不变
--- PASS: TestCompareRegression              # REQ-4 专用五场景回归
       --- PASS: TestCompareRegression/equal
       --- PASS: TestCompareRegression/first_differing_byte
       --- PASS: TestCompareRegression/tail_different
       --- PASS: TestCompareRegression/reverse
       --- PASS: TestCompareRegression/sort_integration
```

## REQ-4 五场景覆盖

- equal：`a==b` 时 `Compare(a,b)==0`
- first_differing_byte：首个不同字节决定结果符号与顺序
- tail_different：差异位于末字节时仍按字节序正确比较
- reverse：`Compare(b,a) == -Compare(a,b)`（反对称）
- sort_integration：`sort.Slice` 以 `Compare<0` 为比较器排序得到按字节序递增结果

回归测试不 `t.Skip`、不放宽既有断言、不使用真实外部服务。Compare 函数语句覆盖率 100%（`util.go:70`，coverage.out 中该函数体 1 语句 279 次执行）。既有测试全部继续通过。

本轮（REQ-5）仅改 `util.go` 公开 GoDoc 注释，不改变编译输入（纯注释，不含构建标签或 go:linkname 等），因此 `source_snapshot` 由上一轮 `4d78c559…` 变为 `af8b538d…`（注释文字变化），`test_snapshot` 保持 `e26de7be…` 不变；UT 结果与覆盖率与上一轮一致。
