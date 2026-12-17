本轮完成。本轮无需改动 `sort.go` / `func.go` —— 现有实现已保持原接口规则，重点用测试把「旧 less 用户不受影响、错误签名与类型化 nil 仍被拒绝」锁定下来。

## 实际变更（本轮）

**`cmp/cmpopts/util_test.go`（`TestPanic`）** 新增输入校验用例：

- `SortSlices((func(_,_ int) int)(nil))` → `invalid less function`（类型化 nil 的 int 比较函数同样拒绝）。
- `SortSlices(func(x int) int {...})` → `invalid less function`（错误元数签名拒绝）。
- `SortMaps((func(_,_ int) int)(nil))` → `invalid less function`。
- `SortMaps(func(x int) int {...})` → `invalid less function`。

前两轮已覆盖的 `func(x,y string) float64`（错误返回类型拒绝）、`strings.Compare`（合法 int 比较）、以及原有 `(func(_,_ int) bool)(nil)` 保持不动。

## 保护性结论（review 确认）

- `func(T,T) bool` 旧路径完全不变：`less` 的 bool 分支仍走 `Bool()`，`sliceSorter.checkSort` 的 `!equal(...)` 与原先 `less(i,j) || less(j,i)` 等价，`mapSorter` 逻辑未变；`TestOptions` 中全部既有 bool 用例（含 NaN 非传递 panic 用例）继续通过。
- 校验消息保持原样 `"invalid less function: %T"`；类型化 nil 在 `IsType` 通过后仍由 `vf.IsNil()` 拒绝，未改变原语义。
- 错误签名（返回类型、元数、入参类型不一致）经 `function.Less` / `function.Compare` 均不匹配而拒绝；int 比较类型仍精确匹配 `int`（`int64` 等不匹配）。

## 验证命令与结果

命令：`go test -count=1 ./...`

```
ok  	github.com/google/go-cmp/cmp	0.707s
ok  	github.com/google/go-cmp/cmp/cmpopts	0.023s
ok  	github.com/google/go-cmp/cmp/internal/diff	0.096s
?   	github.com/google/go-cmp/cmp/internal/flags	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/function	0.005s
?   	github.com/google/go-cmp/cmp/internal/testprotos	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo1	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo2	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/value	0.004s
```

退出码：`0`（全部通过）。

补充定向验证：`go test -count=1 -run 'TestPanic/SortSlices|TestPanic/SortMaps' -v ./cmp/cmpopts/` 共 10 个子测试全部 PASS。

`gofmt -l` 对三个涉及文件均无输出。

本轮到此结束，未执行模拟编译、部署、功能测试、AB 或 CD。