# Unit test：Compare(a, b UUID) int（本次实际执行）

- 结论：passed
- source_snapshot：`3dabd01bdb7e7ddaa14175a361ed89112ea3f8056341d82edd55a6126dfa1768`（17 项）
- test_snapshot：`f260d818a2bd835a28be94c4dd14e3b5bc2af95e0800ce1d0d3d47c1b5fe9775`（6 项）
- 时间：2026-12-05T14:26:10Z

## 命令、退出码与结果

| 字段 | 值 |
| --- | --- |
| command | `go test -count=1 ./...` |
| exit_code | `0` |
| result | `ok  	github.com/google/uuid	0.056s` |

原始输出见 `raw.log`；完整 verbose 输出见 `verbose.log`。

## 回归用例实际发现与执行

`go test -count=1 -list 'Compare' ./...` 实际发现 6 个测试函数：

- `TestCompare`
- `TestCompareEveryBytePosition`
- `TestCompareUnsignedBytes`
- `TestCompareNotVersionOrTimeOrdering`
- `TestCompareTransitivity`
- `TestCompareSortStable`

`go test -count=1 -v -run 'TestCompare' ./...` 全部 PASS，子用例：

- `TestCompare/equal_nil`、`TestCompare/equal_all_ff`（相等）
- `TestCompare/first_byte_differs`、`TestCompare/first_differing_byte_decides`（首个不同字节）
- `TestCompare/last_byte_differs`（尾部/末字节 byte[15] 不同）
- `TestCompare/nil_less_than_ff`、`TestCompare/ff_greater_than_nil`（反向，含反对称断言 `Compare(b,a) == -want`）
- `TestCompareSortStable/*`（排序集成，`sort.SliceStable` 后相邻非降序且 multiset 不变）
- `TestCompareEveryBytePosition`（完整 16 字节逐一参与比较，含 byte[15]）
- `TestCompareUnsignedBytes/byte_0|byte_6|byte_15`（0x80 > 0x7F，无符号 0..255）
- `TestCompareNotVersionOrTimeOrdering/*`（非版本位/非时间排序）
- `TestCompareTransitivity/*`（严格/相等可传递）

五类回归场景（相等、首个不同字节、尾部不同、反向/反对称、排序集成）均有对应实际运行的用例，无 `t.Skip`/`t.SkipNow`、无 build tag 排除、未放宽断言、未使用真实外部服务。

## 覆盖率（补充，非必需）

计划 `coverage_required = false`，未作为本任务门禁。既有记录（attempt 0001）补充测量语句覆盖率 87.7%，仅作记录。

## 约束核对

- 未跳过旧用例：`go test -count=1 ./...` 运行包内全部测试（含既有 `uuid_test.go`、`null_test.go`、`seq_test.go`、`sql_test.go`、`json_test.go`），退出码 0。
- 未放宽断言：`util_test.go` 中无 `t.Skip`/`t.SkipNow`/build tag，断言保持 `-1/0/+1` 严格语义。
- 未使用真实外部服务：`util_test.go` 无 `http`/`net`/`Dial`/`Listen`/`exec.Command` 等调用，仅确定性进程内输入。
