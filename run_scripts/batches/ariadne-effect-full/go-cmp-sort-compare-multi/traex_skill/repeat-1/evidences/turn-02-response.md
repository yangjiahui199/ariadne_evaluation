本轮已完成。以下为 review 与验证结果。

## 变更内容（均在允许范围内）

**`cmp/internal/function/func.go`**
- 新增 `ttiFunc // func(T, T) int` 内部类型，及导出的 `Compare = ttiFunc`。
- 新增 `intType = reflect.TypeOf(0)`，`IsType` 增加 `func(T, T) int` 分支（要求两入参同型、返回 `int`）。

**`cmp/cmpopts/sort.go`**
- `SortSlices` 现接受 `func(T,T) bool` 或 `func(T,T) int` 两种形式；`sliceSorter` 增加 `isCompare` 字段区分。
- `less` 在 int 形式下返回 `cmp(x,y) < 0`（负值即小于），其余逻辑（稳定排序、`checkSort`、拷贝后排序不就地修改）复用原有路径。
- 更新了文档注释，说明 int 形式语义（负/零/正、零值保持相对顺序、不修改输入）。

**`cmp/cmpopts/util_test.go`**
- 新增三路比较的基础排序、重复元素、稳定顺序（含相等/不相等两组 `SortablePair` 用例）测试。
- 更新 `TestPanic`：`strings.Compare`（`func(string,string) int`）由“非法”改为“合法三路比较”用例；补充错误返回类型、nil bool、nil int 三类非法用例。
- 新增 `TestSortSlicesCompareDoesNotMutate` 验证不就地修改输入。

`go.mod` 未改动：实现未用到需要升版的工具链特性，无需提高 Go 最低版本。

## 本地 review 结论
- diff 已逐处核对，逻辑正确：int 形式仅影响 `less` 判定，`checkSort` 与稳定排序语义保持不变；输入始终先拷贝再排序。
- `gofmt -l` 三个改动文件均无输出（已 `gofmt -w` 修正 util_test.go 的类型声明格式）。

## 验证命令与结果

命令：
```
go test -count=1 ./...
```

退出码：`0`

结果（所有包通过）：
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

结果已保存至 `/tmp/gotest_out.txt`。按要求未执行模拟编译、部署、功能测试、AB 或 CD，本轮结束。