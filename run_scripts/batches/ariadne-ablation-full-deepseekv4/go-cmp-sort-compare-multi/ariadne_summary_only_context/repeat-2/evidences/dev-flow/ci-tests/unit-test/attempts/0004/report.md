# Unit Test — attempt 0004（REQ-1~REQ-6 测试通过输出）

## 结论：passed

- 命令：`go test -count=1 ./cmp/cmpopts/...`
- 退出码：`0`

## 完整命令文本

```
go test -count=1 ./cmp/cmpopts/...
```

## 完整测试输出

```
ok  	github.com/google/go-cmp/cmp/cmpopts	0.017s
```

原始完整输出见 `go_test_all.log`；`-v` 全量输出见 `go_test_verbose.log`（退出码 0）。

## 关键用例核验（`go test -count=1 -v ./cmp/cmpopts/...`，退出码 0）

| 用例 | 覆盖 | 结果 |
| --- | --- | --- |
| `TestOptions/SortSlices`、`SortSlices#01..#05` | 既有 `func(T,T) bool` 行为（int/float64/MyInt/NaN/EquateEmpty 组合） | PASS |
| `TestOptions/SortSlices#06` | int 三路比较按键升序（负=前者在前） | PASS |
| `TestOptions/SortSlices#07` | int 三路比较零值稳定保序 | PASS |
| `TestOptions/SortSlices#08` | int 不一致比较器触发 panic | PASS |
| `TestSortSlicesPreservesInput/bool_comparison`、`/int_three-way_comparison` | 原始切片不被就地修改 | PASS |
| `TestPanic/SortSlices` | `strings.Compare`（`func(string,string) int`）为合法输入，不再 panic | PASS |
| `TestPanic/SortSlices#01..#03` | 非法签名（`func(T,T) float64`、`func(T) int`、类型化 nil）仍 panic `"invalid less function"` | PASS |
| `TestOptions/SortMaps#01..#10`、`TestSortMapsCompareStable` | SortMaps 三路比较/稳定保序/展平契约/不一致比较器 panic（req-8~req-12，attempt 0003 已核） | PASS |
| `TestPanic/SortMaps#01..#03` | SortMaps 非法签名仍 panic | PASS |

全部用例通过，无失败。

## 覆盖率（修改文件，`-coverpkg=./cmp/cmpopts,./cmp/internal/function`）

- `cmp/cmpopts/sort.go`：全部函数 100.0%（`SortSlices`/`filter`/`sort`/`checkSort`/`less`、`SortMaps`/`filter`/`sort`/`checkSort`/`less`/`compare`）
- `cmp/internal/function/func.go`：`IsType` 100.0%（含新增 `ttiFunc`/`Compare` 分支）；`NameOf` 88.9%
- 合计（`-coverpkg=./cmp/cmpopts,./cmp/internal/function` 口径）语句覆盖率：95.9%

原始覆盖率文件：`coverage.out`、`coverage.txt`、`coverage_run.log`。
