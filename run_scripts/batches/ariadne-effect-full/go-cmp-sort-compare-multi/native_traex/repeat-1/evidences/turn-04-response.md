本轮完成。旧 `func(T,T) bool` 路径保持不变，输入校验已用测试锁定。

## 本轮变更内容

本轮只新增回归测试（`cmp/cmpopts/util_test.go` 的 `TestPanic`），生产代码无需改动——前两轮的校验逻辑已满足要求：

- `SortSlices` / `SortMaps` 各新增两条拒绝用例：
  - 类型化 nil 的 `func(_, _ int) int`（三路比较 nil）→ `invalid less function`
  - 错误签名 `func(int) bool`（参数个数错误）→ `invalid less function`
- 连同已有的 `func(x, y string) int64`（错误返回类型）与类型化 nil `func(_, _ int) bool`，覆盖了“错误签名”与“类型化 nil”两类校验。

## 本地 review 结论（保护旧 less 与输入校验）

校验逻辑（`cmp/cmpopts/sort.go` 两处相同）：

```go
if (!function.IsType(vf.Type(), function.Less) &&
    !function.IsType(vf.Type(), function.Compare)) || vf.IsNil() {
    panic(fmt.Sprintf("invalid less function: %T", lessFunc))
}
```

- **旧 `func(T,T) bool` 用户不受影响**：`isCompare` 仅在返回类型精确为 `int` 时为真（`Compare` 校验 `t.Out(0) == intType`）；布尔函数走 `out.Bool()`，与原始 `less` 逐字等价，`filter`/`sort`/`checkSort` 未变。
- **类型化 nil 拒绝**：
  - `func(T,T) bool` nil：`IsType(Less)=true` → 短路到 `vf.IsNil()=true` → panic。
  - `func(T,T) int` nil：`IsType(Compare)=true` → 短路到 `vf.IsNil()=true` → panic。
- **错误签名拒绝**：`func(T,T) int64`、`func(int) bool` 均使 `IsType(Less)` 与 `IsType(Compare)` 同时为 false → panic。
- **未类型化 nil**：`reflect.ValueOf(nil)` 为零值，`vf.Type()` 为 nil，两个 `IsType` 均 false 先短路，不会触碰到 `vf.IsNil()`，避免 reflect 对零值的 panic。
- 无 `go.mod` 改动（未引入新依赖或 Go 1.21 特性）。

## 测试结果

命令：`go test -count=1 ./...`

退出码：`0`

结果：
```
ok  	github.com/google/go-cmp/cmp	0.660s
ok  	github.com/google/go-cmp/cmp/cmpopts	0.014s
ok  	github.com/google/go-cmp/cmp/internal/diff	0.097s
?   	github.com/google/go-cmp/cmp/internal/flags	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/function	0.015s
?   	github.com/google/go-cmp/cmp/internal/testprotos	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo1	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo2	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/value	0.005s
```

补充：`gofmt -l` 无输出，`go vet` 对 `cmp/cmpopts` 与 `cmp/internal/function` 无告警。未执行模拟编译、部署、功能测试、AB 或 CD。本轮结束。