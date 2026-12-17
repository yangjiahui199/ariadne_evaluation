本轮完成。核心是核对并锁定两条约束：旧 `func(T,T) bool` 路径不受影响，错误签名与类型化 nil 仍按原规则拒绝。

## 本轮实际变更（均在允许范围内）

生产代码无需改动——前两轮实现已满足这两条约束。本轮做的是**核对确认 + 补充针对性回归测试**：

**`cmp/cmpopts/util_test.go`**
- 新增 `TestSortCompareValidation`：对 `SortSlices` 与 `SortMaps` 逐一验证
  - 旧 `func(x,y int) bool` 仍被接受（不 panic）；
  - 新 `func(x,y int) int` 被接受；
  - 错误签名被拒绝：入参类型不一致（`func(int,string) bool`）、参数个数错误（`func(int) bool`）、返回类型错误（`func(int,int) string`）、可变参数（`func(...int) int`）；
  - 类型化 nil 被拒绝：`(func(int,int) bool)(nil)` 与 `(func(int,int) int)(nil)`。

## 本地 review 结论

核对 `cmp/cmpopts/sort.go` 现有实现：
- **旧 less 不受影响**：`SortSlices`/`SortMaps` 先判 `function.Less`（`func(T,T) bool`），`sliceSorter.less`/`mapSorter.less` 中 `isCompare == false` 时仍走原 `fnc.Call(...)[0].Bool()` 路径，行为与基线完全一致（`TestOptions` 中全部既有 bool 用例、含 SortSlices 偏序容错与 SortMaps 全序用例均通过）。
- **输入校验保持原规则**：`(!isLess && !isCompare) || vf.IsNil()` 仍以 panic `invalid less function` 拒绝所有非 `func(T,T) bool`/`func(T,T) int` 签名及类型化 nil；`function.IsType` 的 `IsVariadic` 检查、`NumIn/NumOut` 与同型入参检查未变。

`go.mod` 未改动（无需升版）；`gofmt -l` 三个改动文件均无输出。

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

新增回归测试已单独跑通（16 个子用例全 PASS）。结果保存于 `/tmp/gotest_out3.txt`。按要求未执行模拟编译、部署、功能测试、AB 或 CD，本轮结束。