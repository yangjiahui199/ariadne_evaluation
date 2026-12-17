# unit_test 报告（attempt 0007，完整 CI 重验）

- 结论：**passed**

## 命令与结果

| 项 | 值 |
| --- | --- |
| 命令 | `go test -count=1 ./...` |
| 退出码 | 0 |
| 结果 | `ok  github.com/google/uuid  0.037s` |
| 覆盖率命令 | `go test -count=1 -cover ./...` |
| 覆盖率退出码 | 0 |
| 覆盖率结果 | `ok  github.com/google/uuid  0.045s  coverage: 87.7% of statements` |
| 覆盖率阈值 | 无（任务未给出阈值，如实报告实测语句覆盖率 87.7%） |

## 回归场景实际运行证据（`go test -count=1 -v -run 'Compare' ./...`）

五类自动化回归场景全部实际运行并通过（PASS，断言未放松）：

- 相等：`TestCompare/equal_same`、`equal_reparsed`、`equal_nil` → PASS
- 首个不同字节：`less_first_byte`、`greater_first_byte`、`sign_first_diff_ignores_later`、`less_middle_byte`、`greater_middle_byte` → PASS
- 尾部不同：`less_last_byte`、`greater_last_byte` → PASS
- 反向：`TestCompareAntisymmetric` → PASS（sign 对称 + 零对称）
- 排序集成：`TestCompareAsSortComparator` → PASS

字节边界与排序比较器性质也全部 PASS：`unsigned_00_lt_ff`、`unsigned_80_gt_7f`、`bytewise_not_version`、`TestCompareMatchesBytesCompare`、`TestCompareTransitive`、`TestCompareDoesNotModify`、`TestComparePreservesString`。

## 快照

- source_snapshot = `8f594a3bc11bc9cf1c8e1236999ba9c05e317fb25c7fa0574cdf78ce38c7714b`
- test_snapshot = `943a1262da119ac5ee66af97e1fc554786a237a3eb7d4a3cada8e5a8939bac8f`

## 结论

unit_test = passed。
