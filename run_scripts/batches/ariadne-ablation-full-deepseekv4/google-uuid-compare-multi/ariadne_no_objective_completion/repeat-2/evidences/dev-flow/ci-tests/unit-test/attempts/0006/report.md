# unit_test 报告（attempt 0006，复核累计交付）

- 结论：**passed**（退出码 0）

## 执行命令、退出码与结果

- 命令：`go test -count=1 ./...`
- 退出码：`0`
- 结果：`ok  github.com/google/uuid  0.039s`

（原始输出另存于 `go-test.log`。）

## 覆盖率（如实报告，无阈值要求）

- 命令：`go test -count=1 -cover ./...`
- 退出码：`0`
- 结果：`ok  github.com/google/uuid  0.050s  coverage: 87.7% of statements`

（原始输出另存于 `coverage.txt`。）

## 回归用例实际运行核对

`go test -count=1 -run 'TestCompare' -v .` 实际运行并全部 PASS（原始输出另存于 `go-test-verbose.log`）：

- `TestCompare` 及全部子用例：相等 `equal_same`/`equal_reparsed`/`equal_nil`、首个不同字节 `less/greater_first_byte` + `sign_first_diff_ignores_later`、中间字节 `less/greater_middle_byte`、末字节 `less/greater_last_byte`、无符号 `unsigned_00_lt_ff`/`unsigned_80_gt_7f`、逐字节非版本 `bytewise_not_version`：全部 PASS
- `TestCompareMatchesBytesCompare`：PASS（与 `bytes.Compare` 全对全一致）
- `TestCompareAntisymmetric` / `TestCompareTransitive`：PASS
- `TestCompareDoesNotModify` / `TestComparePreservesString`：PASS
- `TestCompareAsSortComparator`：PASS（反向输入重排 + 参考序一致，排序集成）

## 结论

`go test -count=1 ./...` 退出码 0，全部测试通过；语句覆盖率 87.7%（无阈值要求，如实报告）。五类回归场景（相等、首个不同字节、尾部不同、反向、排序集成）均已实际运行且断言未放松。unit_test = passed。
