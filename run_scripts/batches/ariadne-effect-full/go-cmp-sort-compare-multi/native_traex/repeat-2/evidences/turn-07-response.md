完成。仅更新了 `cmp/cmpopts/sort.go` 的公开 GoDoc，无功能变更。

## 变更内容（本轮）

**`SortSlices` GoDoc 补充**
- 明确两种允许签名 `func(T,T) bool` / `func(T,T) int`。
- 明确 `func(T,T) int` 的负值排序方向：x 小于 y 返回负值、大于返回正值、相等返回零，并注明「负值不必恰好为 -1」。
- 明确切片稳定性：比较结果为零时保持 x、y 相对顺序，排序对「比较相等」的元素是稳定的。
- 新增兼容示例（缩进代码块，GoDoc 可渲染）：
  ```
  SortSlices(func(x, y int) bool { return x < y }) // func(T, T) bool
  SortSlices(func(x, y int) int { return x - y })  // func(T, T) int
  ```

**`SortMaps` GoDoc 补充**
- 同样明确两种允许签名与负值排序方向（含「负值不必恰好为 -1」）。
- 明确 map 键须构成全序：「键必须构成全序，因此两个不同键不得比较相等」。
- 新增键排序兼容示例（两种形式）。
- 保留展平为 `[]struct{K, V}` 及 `cmp.Comparer`/`K.Equal` 可比较键的既有说明。

## Review 结论

- 本轮 diff 仅涉及两个函数的 GoDoc 注释，未改动任何可执行逻辑。
- 文档表述与实现一致：负值即小于、零比较保持稳定顺序（`sort.SliceStable`）、map 键须全序（`checkSort` 对「不同键比较相等」会 panic）。
- 示例使用 `int` 字面量与闭包，无需新增 import；代码块缩进为 tab，符合 GoDoc 预格式化块规范。
- `gofmt -l cmp/cmpopts/sort.go` 无输出；`go vet ./cmp/cmpopts/` 通过；`go.mod` 未改动。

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