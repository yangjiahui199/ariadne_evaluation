完成。本轮核心是回归保护：确认既有 `func(T,T) bool` 行为不变，并补充输入校验的回归测试。

## 变更内容（本轮）

生产代码无需改动 —— 前两轮实现的校验逻辑已满足本轮约束，本轮通过新增测试将其锁定：

**`cmp/cmpopts/util_test.go`（`TestPanic` 新增回归用例）**
- `SortSlices` / `SortMaps` 各新增：
  - 类型化 nil 的 `func(T,T) int` 仍拒绝（`invalid less function`）；
  - 错误入参个数 `func(T) bool` 仍拒绝；
  - 错误返回类型 `func(T,T) string` 仍拒绝；
  - 入参类型不一致 `func(int, string) bool` 仍拒绝（沿用 `Less` 要求 `In(0) == In(1)` 的原规则）。
- 既有的 bool 正例（`TestOptions` 中大量 `func(T,T) bool` 用例）继续通过，验证旧 less 用户不受影响。

## Review 结论

对 `SortSlices`/`SortMaps` 的校验表达式复核：

```go
if (!function.IsType(vf.Type(), function.Less) && !function.IsType(vf.Type(), function.Compare)) || vf.IsNil() {
    panic(...)
}
```

- 类型化 nil（bool 或 int 形式）：类型匹配时 `IsNil()` 返回 true → 拒绝。
- 未类型化 nil：`vf.Type()` 为 nil，`IsType` 返回 false，`||` 左侧短路，不会对 invalid Value 调用 `IsNil()`（避免 panic），最终拒绝。
- 错误签名（入参个数/返回类型/入参不一致）：`Less` 与 `Compare` 均不匹配 → 拒绝，与原 `function.Less` 规则一致。
- `function.Compare`（`ttiFunc`）同样要求 `In(0) == In(1)` 且 `Out(0) == int`，未放宽原校验。

`gofmt -l` 三个改动文件无输出，`go.mod` 无变更。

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