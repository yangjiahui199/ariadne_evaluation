# Unit Test — attempt 0003

## 结论：passed

- 命令：`go test -count=1 ./...`
- 退出码：`0`

## 完整命令文本

```
go test -count=1 ./...
```

## 完整测试输出

```
ok  	github.com/google/go-cmp/cmp	0.943s
ok  	github.com/google/go-cmp/cmp/cmpopts	0.027s
ok  	github.com/google/go-cmp/cmp/internal/diff	0.120s
?   	github.com/google/go-cmp/cmp/internal/flags	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/function	0.014s
?   	github.com/google/go-cmp/cmp/internal/testprotos	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo1	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo2	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/value	0.021s
```

原始完整输出见 `go_test_all.log`。

## 验收点核验（`go test -count=1 -v -run 'TestOptions|TestSortSlicesPreservesInput|TestSortMapsCompareStable|TestPanic' ./cmp/cmpopts`，退出码 0）

| 验收要求 | 对应测试 | 结果 |
| --- | --- | --- |
| `SortMaps` 三路比较按键升序排序 | `TestOptions/SortMaps#06`（`func(x,y int) int { return x-y }`） | PASS |
| `SortMaps` 三路比较零值键保持相对顺序且不误报 partial order | `TestSortMapsCompareStable`（按长度比较，等长键保序） | PASS |
| 展平契约：键不被改包/转换，`Time.Equal` 仍生效（int 形式） | `TestOptions/SortMaps#07` | PASS |
| 展平契约：`cmp.Comparer` 仍生效（int 形式） | `TestOptions/SortMaps#08` | PASS |
| `SortMaps` 不一致三路比较器触发 panic | `TestOptions/SortMaps#10`（`func(x,y int) int { return 1 }`，wantPanic） | PASS |
| `SortMaps` 既有 bool 行为不回退 | `TestOptions/SortMaps#01..#05`、`EquateEmpty+SortSlices+SortMaps` | PASS |
| `SortMaps(strings.Compare)` 不再 panic | `TestPanic/SortMaps` | PASS |
| `SortMaps` 非法签名（`func(T,T) float64`、`func(T) int`、nil）仍 panic | `TestPanic/SortMaps#01`、`#02`、`#03` | PASS |
| `SortSlices` 三路比较按升序排序 | `TestOptions/SortSlices#06` | PASS |
| `SortSlices` 零比较保持稳定顺序 | `TestOptions/SortSlices#07` | PASS |
| `SortSlices` 原始切片不被就地修改（bool 与 int 形式） | `TestSortSlicesPreservesInput/bool_comparison`、`/int_three-way_comparison` | PASS |
| `SortSlices` 不一致三路比较器触发 panic | `TestOptions/SortSlices#08` | PASS |
| `SortSlices(strings.Compare)` 不再 panic | `TestPanic/SortSlices` | PASS |
| `SortSlices` 非法签名仍 panic | `TestPanic/SortSlices#01..#03` | PASS |

全部用例通过，无失败。

## 覆盖率（修改文件，跨包插桩 `-coverpkg=./...`）

- `cmp/cmpopts/sort.go`：全部函数 100.0%（含新增 `mapSorter.compare`、`mapSorter.less` 的 `isCompare` 分支、`checkSort` 的 int 分支）
- `cmp/internal/function/func.go`：`IsType` 100.0%（含新增 `ttiFunc` 分支）
- 全仓（`-coverpkg=./...` 口径）总语句覆盖率：78.2%（cmp）、55.1%（cmp/cmpopts）等，见 `coverage_run.log`

原始覆盖率文件：`coverage_crosspkg.out`、`coverage.txt`、`coverage_run.log`。
