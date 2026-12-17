# Unit Test — attempt 0001

## 结论：passed

- 命令：`go test -count=1 ./...`
- 退出码：`0`

## 完整命令文本

```
go test -count=1 ./...
```

## 完整测试输出

```
ok  	github.com/google/go-cmp/cmp	0.649s
ok  	github.com/google/go-cmp/cmp/cmpopts	0.058s
ok  	github.com/google/go-cmp/cmp/internal/diff	0.146s
?   	github.com/google/go-cmp/cmp/internal/flags	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/function	0.014s
?   	github.com/google/go-cmp/cmp/internal/testprotos	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo1	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo2	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/value	0.005s
```

原始完整输出见 `go_test_all.log`。

## 验收点核验（`go test -count=1 -v -run 'TestOptions|TestSortSlicesPreservesInput|TestPanic' ./cmp/cmpopts`，退出码 0）

| 验收要求 | 对应测试 | 结果 |
| --- | --- | --- |
| 三路比较（负值=前者小于后者）按升序排序 | `TestOptions/SortSlices#06`（`func(x,y int) int { return x-y }`） | PASS |
| 比较结果为零时保持稳定顺序 | `TestOptions/SortSlices#07`（按长度比较，等长元素保序） | PASS |
| 原始输入切片不被就地修改 | `TestSortSlicesPreservesInput/bool_comparison`、`/int_three-way_comparison` | PASS |
| 不一致三路比较器触发 panic | `TestOptions/SortSlices#08`（`wantPanic: true`） | PASS |
| `SortSlices(strings.Compare)` 不再 panic | `TestPanic/SortSlices` | PASS |
| 非法签名（`func(T,T) float64`、`func(T) int`、nil）仍 panic | `TestPanic/SortSlices#01`、`#02`、`#03` | PASS |
| `SortMaps(strings.Compare)` 仍 panic（SortMaps 未变） | `TestPanic/SortMaps` | PASS |

全部用例通过，无失败。

## 覆盖率（修改文件，跨包插桩 `-coverpkg=./...`）

- `cmp/cmpopts/sort.go`：全部函数 100.0%（含新增 `less` 的 `isCompare` 分支）
- `cmp/internal/function/func.go`：`IsType` 100.0%（含新增 `ttiFunc` 分支）

原始覆盖率文件：`coverage.out`、`coverage_crosspkg.out`、`coverage.txt`。
