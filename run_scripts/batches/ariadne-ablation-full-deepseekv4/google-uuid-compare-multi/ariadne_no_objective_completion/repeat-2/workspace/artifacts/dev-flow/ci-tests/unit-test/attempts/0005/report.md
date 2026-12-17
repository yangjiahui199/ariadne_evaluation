# unit_test 报告（attempt 0005）

- 结论：**passed**（退出码 0）

## 执行命令、退出码与结果

- 命令：`go test -count=1 ./...`
- 退出码：`0`
- 结果：`ok  github.com/google/uuid  0.058s`

（原始输出另存于 `go-test.log`。）

## 覆盖率（如实报告，无阈值要求）

- 命令：`go test -count=1 -cover ./...`
- 退出码：`0`
- 结果：`ok  github.com/google/uuid  0.064s  coverage: 87.7% of statements`

（原始输出另存于 `coverage.txt`。）

## 回归用例实际运行核对

`go test -count=1 -run 'TestCompare' -v ./...` 实际运行并全部 PASS（原始输出另存于 `go-test-verbose.log`）：

- `TestCompare` 及全部子用例（相等 equal_same/equal_reparsed/equal_nil、首字节 less/greater_first_byte、首个不同字节决定符号 sign_first_diff_ignores_later、中间字节 less/greater_middle_byte、末字节 less/greater_last_byte、无符号 0x00 vs 0xFF / 0x80 vs 0x7F、逐字节而非版本位 bytewise_not_version）：PASS
- `TestCompareMatchesBytesCompare`：PASS
- `TestCompareAntisymmetric` / `TestCompareTransitive`：PASS
- `TestCompareDoesNotModify` / `TestComparePreservesString`：PASS
- `TestCompareAsSortComparator`：PASS

## 结论

`go test -count=1 ./...` 退出码 0，全部测试通过；语句覆盖率 87.7%（无阈值要求，如实报告）。Compare 的 -1/0/+1 语义、完整 16 字节逐字节无符号字典序实现与文档说明一致。unit_test = passed。
