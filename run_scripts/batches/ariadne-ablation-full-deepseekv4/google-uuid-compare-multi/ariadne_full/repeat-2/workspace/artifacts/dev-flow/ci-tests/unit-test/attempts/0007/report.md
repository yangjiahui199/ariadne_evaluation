# unit_test 报告（attempt 0007）

本轮为完整 CI（CON-5）的本地命令三连。按任务要求在候选上依次执行三条命令，逐一记录命令文本、退出码与结果。

## 命令 1：`go test -count=1 ./...`

- 退出码：`0`
- 结果：
```
ok  	github.com/google/uuid	0.039s
```

## 命令 2：`go build ./...`

- 退出码：`0`
- 结果：无输出（构建成功）

## 命令 3：`go test -count=1 ./...`

- 退出码：`0`
- 结果：
```
ok  	github.com/google/uuid	0.043s
```

三条命令退出码均为 0，全部用例通过，满足 AC-19 / CI-2。

## 测试结果明细

Compare 相关 7 个测试函数全部 PASS（verbose 输出见 `go-test-verbose.log`）：

- `TestCompare`（12 个子用例）：equal_nil_uuid、equal_non-zero_uuid、a_less_than_b_at_first_byte、a_greater_than_b_at_first_byte、a_less_than_b_at_middle_byte、a_greater_than_b_at_middle_byte、a_less_than_b_at_last_byte、a_greater_than_b_at_last_byte、unsigned_byte_comparison、first_differing_byte_decides_regardless_of_later_bytes、raw_byte_order_not_version-based_ordering、bytes_after_timestamp_region_decide_result
- `TestCompareAntisymmetry`（反向/反对称）
- `TestCompareNilMinimumAndMaxUpperBound`（AC-17：16 个 0xff 字节作最大上界，Nil 最小）
- `TestCompareTransitivity`（可传递）
- `TestCompareAsSortComparator`（sort.Slice + Compare 排序集成）
- `TestCompareDoesNotModifyInputs`（不修改 UUID 输入）
- `TestCompareDoesNotChangeString`（不改变原 String 表示）

覆盖五类回归验收标准（AC-4 / AC-7..AC-17）：相等返回 0、首个不同字节决定结果、尾部不同（末字节/第 16 字节参与）、反向/反对称、排序集成（可传递、不修改传入 UUID 值、不改变原 String 表示），以及完整 16 字节、首/中/末字节、无符号字节、非版本位/时间排序、Nil 上界 16 个 0xff 字节边界。

测试卫生（CON-8/CON-9/CON-10）：本轮新增 `util_test.go` 无 `t.Skip`，全部用例实际执行；未放松既有断言；未使用真实外部服务。`go test -v` 中的 `--- SKIP: TestClockSeqRace` 来自既有 `seq_test.go`（基线自带 `-regressions` 开关，文件哈希未变，本轮未改动），非本轮新增回归。

## 覆盖率（口径：整个包 `github.com/google/uuid`，`./...`）

- statements：`87.7%`
- `Compare`（util.go:37）：`100.0%`
- `randomBits`（util.go:42）：`50.0%`
- `xtob`（util.go:69）：`100.0%`

覆盖率阈值未指定（plan 中 `coverage_threshold=null`），以上为真实测量值（如实报告）。

## 结论

**unit_test: passed**（三条命令退出码均 0，全部用例通过，真实语句覆盖率 87.7%）。

原始证据：
- `cmd1-go-test.stdout.log` / `cmd1.exit`（命令 1 输出与退出码）
- `cmd2-go-build.stdout.log` / `cmd2.exit`（命令 2 输出与退出码）
- `cmd3-go-test.stdout.log` / `cmd3.exit`（命令 3 输出与退出码）
- `go-test-verbose.log`（`go test -v` 用例明细）
- `coverage.out`（原始 coverprofile）
- `coverage.txt`（`go tool cover -func` 明细）
- `go-test-cover.stdout.log`（覆盖率运行输出）
