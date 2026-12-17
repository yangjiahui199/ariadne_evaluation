# unit_test 报告（attempt 0006）

## 命令文本

```
go test -count=1 ./...
```

## 退出码

`0`

## 测试结果

```
ok  	github.com/google/uuid	0.042s
```

Compare 相关 7 个测试函数全部 PASS（verbose 输出见 `go-test-verbose.log`）：

- `TestCompare`（12 个子用例）：
  - equal_nil_uuid（相等返回 0）
  - equal_non-zero_uuid（相等返回 0）
  - a_less_than_b_at_first_byte
  - a_greater_than_b_at_first_byte
  - a_less_than_b_at_middle_byte
  - a_greater_than_b_at_middle_byte
  - a_less_than_b_at_last_byte（尾部不同 / 末字节参与）
  - a_greater_than_b_at_last_byte（尾部不同 / 末字节参与）
  - unsigned_byte_comparison（0x80 vs 0x7f → 1）
  - first_differing_byte_decides_regardless_of_later_bytes（首个不同字节决定结果）
  - raw_byte_order_not_version-based_ordering（原始字节序而非版本位）
  - bytes_after_timestamp_region_decide_result（原始字节序而非时间排序）
- `TestCompareAntisymmetry`（反向/反对称 Compare(a,b)==-Compare(b,a)）
- `TestCompareNilMinimumAndMaxUpperBound`（AC-17：16 个 0xff 字节作最大上界，Nil 最小）
- `TestCompareTransitivity`（可传递）
- `TestCompareAsSortComparator`（排序集成：sort.Slice + Compare）
- `TestCompareDoesNotModifyInputs`（不修改 UUID 输入）
- `TestCompareDoesNotChangeString`（不改变原 String 表示）

覆盖五类回归验收标准：相等返回 0、首个不同字节决定结果、尾部不同（末字节/第 16 字节参与）、反向/反对称、排序集成（可传递、不修改传入 UUID 值、不改变原 String 表示），以及完整 16 字节、首/中/末字节、无符号字节、非版本位/时间排序、Nil 上界 16 个 0xff 字节的边界用例（AC-4 / AC-7..AC-17）。

测试卫生（CON-8/CON-9/CON-10）：本轮新增 `util_test.go` 无 `t.Skip`，全部用例实际执行；未放松既有断言；未使用真实外部服务。`go test -v` 中的 `--- SKIP: TestClockSeqRace` 来自既有的 `seq_test.go`（基线自带 `-regressions` 开关，文件哈希未变，本轮未改动），非本轮新增回归。

## 覆盖率（口径：整个包 `github.com/google/uuid`，`./...`）

- statements：`87.7%`
- `Compare`（util.go:37）：`100.0%`
- `randomBits`（util.go:42）：`50.0%`
- `xtob`（util.go:69）：`100.0%`

覆盖率阈值未指定（plan 中 `coverage_threshold=null`），以上为真实测量值（如实报告，不声称达标）。

## 结论

**unit_test: passed**（退出码 0，全部用例通过）。

原始证据：
- `go-test.stdout.log`（`go test -count=1 ./...` 命令输出）
- `go-test-verbose.log`（Compare 用例 verbose 明细）
- `coverage.out`（原始 coverprofile）
- `coverage.txt`（`go tool cover -func` 明细）
- `go-test-cover.stdout.log`（覆盖率运行输出）
