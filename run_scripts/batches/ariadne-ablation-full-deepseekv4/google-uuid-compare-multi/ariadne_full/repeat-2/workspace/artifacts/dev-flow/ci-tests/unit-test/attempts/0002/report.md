# unit_test 报告（attempt 0002）

## 命令文本

```
go test -count=1 ./...
```

## 退出码

`0`

## 测试结果

```
ok  	github.com/google/uuid	0.042s	coverage: 87.7% of statements
```

`TestCompare` 的 12 个子用例全部 PASS：

- equal_nil_uuid
- equal_non-zero_uuid
- a_less_than_b_at_first_byte
- a_greater_than_b_at_first_byte
- a_less_than_b_at_middle_byte
- a_greater_than_b_at_middle_byte
- a_less_than_b_at_last_byte
- a_greater_than_b_at_last_byte
- unsigned_byte_comparison（0x80 vs 0x7f → 1）
- first_differing_byte_decides_regardless_of_later_bytes（首个不同字节决定结果）
- raw_byte_order_not_version-based_ordering（原始字节序而非版本位）
- bytes_after_timestamp_region_decide_result（原始字节序而非时间排序）

覆盖相等 / 小于 / 大于三种关系、首 / 中 / 末（第 16）字节差异、无符号字节比较（0x80 > 0x7f）、首个不同字节决定结果、末字节参与比较、原始字节字典序而非版本位或时间排序，并额外校验反对称性 `Compare(b, a) == -Compare(a, b)`（AC-4 / AC-7..AC-11）。

## 覆盖率（口径：整个包 `github.com/google/uuid`，`./...`）

- statements：`87.7%`
- `Compare`（util.go:17）：`100.0%`
- `xtob`（util.go:49）：`100.0%`
- `randomBits`（util.go:22）：`50.0%`

覆盖率阈值未指定，以上为真实测量值（如实报告，不声称达标）。

## 结论

**unit_test: passed**（退出码 0，全部用例通过）。

原始证据：
- `go-test.stdout.log`（命令输出）
- `coverage.out`（原始 coverprofile）
- `coverage.txt`（`go tool cover -func` 明细）
