# Unit test：Compare(a, b UUID) int

- 结论：passed
- source_snapshot：`3dabd01bdb7e7ddaa14175a361ed89112ea3f8056341d82edd55a6126dfa1768`
- test_snapshot：`f260d818a2bd835a28be94c4dd14e3b5bc2af95e0800ce1d0d3d47c1b5fe9775`
- 时间：2026-12-05T13:47:36Z

## 命令、退出码与结果

| 字段 | 值 |
| --- | --- |
| command | `go test -count=1 ./...` |
| exit_code | `0` |
| result | `ok  	github.com/google/uuid	0.041s` |

原始输出见 `raw.log`。

## 用例覆盖（Compare 相关）

| 测试 | 覆盖验收点 |
| --- | --- |
| `TestCompare`（7 个子用例） | 相等 0、Nil<全FF -1、首/末字节差异、首个不同字节决定、反对称、返回值 ∈ {-1,0,+1}、纯函数（值不变、`String()` 不变） |
| `TestCompareEveryBytePosition` | 完整 16 字节逐一参与比较（byte[0]..byte[15]） |
| `TestCompareUnsignedBytes` | 0x80 > 0x7F（byte 0/6/15），无符号 0..255 |
| `TestCompareNotVersionOrTimeOrdering` | 非版本位、非时间排序 |
| `TestCompareTransitivity` | 严格可传递 + 相等可传递 |
| `TestCompareSortStable` | `sort.SliceStable` 排序非降序、multiset 不变 |

全部 Compare 相关测试 PASS（详见 `verbose.log`）；`go test -count=1 ./...` 覆盖全部包测试，退出码 0。

## 覆盖率（补充，非必需）

计划 `coverage_required = false`。补充执行 `go test -count=1 -cover ./...` 退出码 0，语句覆盖率 87.7%（`ok github.com/google/uuid coverage: 87.7% of statements`），仅作记录，不作为本任务门禁。
