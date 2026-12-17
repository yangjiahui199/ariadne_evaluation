完成。已实现 `SortSlices` 接受三路比较，并完成本地 review 与 UT。

## 变更内容

**`cmp/internal/function/func.go`**
- 新增内部枚举 `ttiFunc // func(T, T) int` 及公开常量 `Compare = ttiFunc`。
- 新增 `intType = reflect.TypeOf(0)`。
- `IsType` 新增 `ttiFunc` 分支：`func(T, T) int`（两入参同型、返回 `int`）。

**`cmp/cmpopts/sort.go`**
- `SortSlices` 校验改为接受 `function.Less`（`func(T,T) bool`）或 `function.Compare`（`func(T,T) int`）。
- `sliceSorter.less` 对 `int` 返回值映射为 `out.Int() < 0`，即负值表示小于；零值保持稳定顺序（沿用 `sort.SliceStable`）。
- 排序仍先 `MakeSlice` 拷贝、在副本上排序，原输入不被就地修改。
- 更新文档注释，说明两种函数形式及三路比较语义。

**`cmp/cmpopts/util_test.go`**
- 新增 `TestOptions` 用例：`func(x,y int) int`、`strings.Compare`、重复元素三路比较。
- 修正原 `TestPanic` 中「`strings.Compare` 签名错误」的断言（现在为合法输入）。
- 新增 `TestSortSlicesCompare`：覆盖排序、零比较时的稳定顺序、不修改原输入。

`SortMaps` 保持不变，仍只接受 `func(T,T) bool`（对应 `TestPanic` 中 `SortMaps(strings.Compare)` 仍应 panic）。

## Review 结论

- `go.mod` 无需变更（未使用任何 1.21+ 特性，Go 1.24.4 下编译通过，`go 1.13` 保持不动）。
- `gofmt -l` 三个改动文件无输出，格式正确。
- 校验逻辑运算符优先级已用括号显式包裹，nil/typed-nil/bool/int 四种输入路径均正确处理（nil 时 `IsNil` 被短路，不会对 invalid Value 调用）。
- `checkSort` 对三路比较器仍有效：零比较构成的相等段不会被误报为 incomparable。

## UT 结果

命令：
```
go test -count=1 ./...
```

退出码：`0`

结果：
```
ok  	github.com/google/go-cmp/cmp
ok  	github.com/google/go-cmp/cmp/cmpopts
ok  	github.com/google/go-cmp/cmp/internal/diff
?   	github.com/google/go-cmp/cmp/internal/flags	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/function
?   	github.com/google/go-cmp/cmp/internal/testprotos	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo1	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo2	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/value
```

本轮按要求只做了 review 与 UT，未执行模拟编译、部署、功能测试、AB 或 CD。