完成。已将三路比较约定扩展到 `SortMaps`，并完成本地 review 与 UT。

## 变更内容（本轮）

**`cmp/cmpopts/sort.go`**
- `SortMaps` 校验改为接受 `function.Less`（`func(T,T) bool`）或 `function.Compare`（`func(T,T) int`）。
- `mapSorter.less` 对 `int` 返回值映射为 `out.Int() < 0`，即按键排序、负值表示小于；`checkSort` 复用 `less`，对「两个不同键比较相等（返回 0）」或乱序仍会触发 `partial order detected`，语义与原来一致。
- 更新文档注释：说明两种函数形式，以及 `func(T,T) int` 的约定（负/正/零，且不同键不得比较相等）。
- 未改 `filter` 与 `sort` 的展平逻辑：仍展平为 `[]struct{K, V}`，因此后续 `cmp.Comparer` 或 `K.Equal` 仍能作用于键，展平契约不变。

**`cmp/cmpopts/util_test.go`**
- 修正原 `TestPanic` 中「`SortMaps(strings.Compare)` 签名错误」断言（现为合法输入）。
- `TestOptions` 新增用例：
  - `SortMaps(func(x, y int) int { return x - y })` 按键排序相等；
  - `SortMaps(strings.Compare)` 字符串键排序相等；
  - 三路比较 + `cmp.Comparer` 组合（按键变换后比较），验证展平后 `cmp.Comparer` 仍能比较键。

`cmp/internal/function/func.go` 本轮无需再改（上一轮已加入 `function.Compare` 与 `ttiFunc`，直接复用）。

## Review 结论

- `go.mod` 无需变更，未引入新依赖或 1.21+ 特性。
- `gofmt -l` 三个改动文件无输出（已 `gofmt -w` 修正 `util_test.go`）。
- 校验逻辑与 `SortSlices` 保持一致，nil / typed-nil / bool / int 四类输入均正确处理。
- `SortMaps` 的 `sort.Slice` 保持非稳定排序（map 键唯一，稳定与否无影响），未改变展平契约。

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