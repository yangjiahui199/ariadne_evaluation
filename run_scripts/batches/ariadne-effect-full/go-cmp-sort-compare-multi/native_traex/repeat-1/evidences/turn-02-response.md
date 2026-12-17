本轮完成。变更、review 与测试结果如下。

## 变更内容

**`cmp/cmpopts/sort.go`**
- `SortSlices` 现在同时接受 `func(T, T) bool` 与 `func(T, T) int`（三路比较，负值表示小于）。
- 新增 `sliceSorter.isCompare` 字段区分两种签名。
- `less` 方法：比较函数返回 `< 0` 视为“小于”，`== 0` 交由 `sort.SliceStable` 保持原相对顺序；布尔函数路径不变。
- 排序仍先拷贝到 `dst` 再排序，不就地修改输入。

**`cmp/internal/function/func.go`**
- 新增函数类型 `ttiFunc // func(T, T) int` 及导出常量 `Compare`。
- 新增 `intType`，`IsType` 增加对 `func(T, T) int`（要求返回类型精确为 `int`）的识别。

**`cmp/cmpopts/util_test.go`**
- `TestOptions` 新增两条用例：`SortSlices(strings.Compare)` 三路比较相等；按 `len` 三路比较时，比较为零的元素保持稳定顺序（`wantEqual: false`）。
- `TestPanic` 将原先「`strings.Compare` 应 panic」的用例改为仍非法的 `func(x, y string) int64` 签名用例。
- 新增 `TestSortSlices`：验证三路比较可正确排序，且不就地修改输入切片。

## 本地 review 结论
- `func.go` 的 `Compare` 类型校验（两入参同型、单出参、出参精确为 `int`）与既有 `Less` 风格一致。
- `SortSlices` 的合法性判断保持短路求值：`(!IsType(Less) && !IsType(Compare)) || vf.IsNil()`，未类型化 `nil` 不会被 `IsNil` 误触发 panic；typed nil func 仍正确 panic。
- `filter`/`checkSort` 复用 `ss.less`，三路比较与布尔 less 的既有不兼容检测（如 NaN 部分序）行为保持一致。
- 未改动 `SortMaps`，其 `func(T,T) int` 仍按预期 panic（对应测试保留）。
- 无需改 `go.mod`（未引入新依赖或 Go 1.21 特性）。

## 测试结果

命令：`go test -count=1 ./...`

退出码：`0`

结果：
```
ok  	github.com/google/go-cmp/cmp	0.569s
ok  	github.com/google/go-cmp/cmp/cmpopts	0.015s
ok  	github.com/google/go-cmp/cmp/internal/diff	0.092s
?   	github.com/google/go-cmp/cmp/internal/flags	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/function	0.002s
?   	github.com/google/go-cmp/cmp/internal/testprotos	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo1	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo2	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/value	0.005s
```

补充：`gofmt -l` 对三个改动文件无输出（格式正确），`go vet` 对 `cmp/cmpopts` 与 `cmp/internal/function` 无告警。未执行模拟编译、部署、功能测试、AB 或 CD。本轮结束。