本轮完成。变更与验证结果如下。

## 实际变更

**`cmp/internal/function/func.go`**
- 新增 `ttiFunc`（`func(T,T) int`）类型与 `Compare` 常量，并新增 `intType` 变量。
- `IsType` 增加 `case ttiFunc`：要求 2 入参同型、1 出参且为 `int`。

**`cmp/cmpopts/sort.go`**
- `SortSlices` 现接受 `func(T,T) bool` 或 `func(T,T) int`；`sliceSorter` 新增 `isLess` 字段区分。
- `less` 对 int 比较函数返回 `结果 < 0`；新增 `equal`（bool 用双向 less 判定、int 用 `== 0` 判定）。
- `checkSort` 用 `!equal(...)` 替换原布尔式，bool 路径语义完全等价，int 路径在非传递比较时同样触发 `incomparable values detected`。
- 排序仍走 `sort.SliceStable` + 拷贝（`dst`），保持稳定顺序且不改原输入。

**`cmp/cmpopts/util_test.go`**
- `TestPanic`：`strings.Compare`（`func(string,string) int`）改为合法（不 panic）；新增 `func(string,string) float64` 非法签名用例。
- `TestOptions`：新增 int 比较函数的排序相等用例、非传递 int 比较函数 panic 用例。
- 新增 `TestSortSlicesCompare`：直接验证 int 比较的排序结果、相等元素稳定顺序、输入不被原地修改。

`go.mod` 无需改动（未使用新语言特性）。

## 本地 review

diff 已逐段核对：`function.Compare` 精确匹配 `int` 返回类型；bool less 的 `filter`/`sort`/`checkSort` 行为与基线等价（`!less(i,j) && !less(j,i)` 判定相等）；int 比较按 `<0 / ==0 / >0` 映射为 less/equal；无 `SortMaps` 及无关行为改动。

## 验证命令与结果

命令：`go test -count=1 ./...`

```
ok  	github.com/google/go-cmp/cmp	0.673s
ok  	github.com/google/go-cmp/cmp/cmpopts	0.017s
ok  	github.com/google/go-cmp/cmp/internal/diff	0.108s
?   	github.com/google/go-cmp/cmp/internal/flags	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/function	0.008s
?   	github.com/google/go-cmp/cmp/internal/testprotos	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo1	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo2	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/value	0.005s
```

退出码：`0`（全部通过）。

本轮到此结束，未执行模拟编译、部署、功能测试、AB 或 CD。