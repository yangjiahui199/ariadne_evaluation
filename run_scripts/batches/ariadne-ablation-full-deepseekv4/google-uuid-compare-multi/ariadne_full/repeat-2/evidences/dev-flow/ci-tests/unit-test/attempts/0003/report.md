# unit_test 报告（attempt 0003）

## 命令文本

```
go test -count=1 ./...
```

## 退出码

`0`

## 测试结果

```
ok  	github.com/google/uuid	0.043s
```

Compare 相关 6 个测试函数全部 PASS：

- `TestCompare`（12 个子用例）：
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
- `TestCompareAntisymmetry`（反对称 Compare(a,b)==-Compare(b,a)）
- `TestCompareTransitivity`（可传递）
- `TestCompareAsSortComparator`（sort.Slice + Compare 排序）
- `TestCompareDoesNotModifyInputs`（不修改 UUID 输入）
- `TestCompareDoesNotChangeString`（不改变原 String 表示）

覆盖相等 / 小于 / 大于三种关系、首 / 中 / 末（第 16）字节差异、无符号字节比较（0x80 > 0x7f）、首个不同字节决定结果、末字节参与比较、原始字节字典序而非版本位或时间排序，以及排序比较器性质（可用作排序比较器、反对称、可传递、不修改 UUID 值、不改变 String 表示）（AC-4 / AC-7..AC-16）。

## 覆盖率（口径：整个包 `github.com/google/uuid`，`./...`）

- statements：`87.7%`
- `Compare`（util.go:23）：`100.0%`
- `xtob`（util.go:55）：`100.0%`
- `randomBits`（util.go:28）：`50.0%`

覆盖率阈值未指定（plan 中 `coverage_threshold=null`），以上为真实测量值（如实报告，不声称达标）。

## 结论

**unit_test: passed**（退出码 0，全部用例通过）。

原始证据：
- `go-test.stdout.log`（命令输出）
- `coverage.out`（原始 coverprofile）
- `coverage.txt`（`go tool cover -func` 明细）
