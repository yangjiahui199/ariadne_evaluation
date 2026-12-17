本轮为累计交付复核，逐项 review 后**未发现缺陷，未做任何改动**。

## 复核结论（按允许范围逐项）

**实现（`cmp/cmpopts/sort.go` + `cmp/internal/function/func.go`）**
- `function.Compare`（`func(T,T) int`）与 `IsType` 分支正确：两入参同型、返回精确 `int`，`IsVariadic` 被排除。
- `SortSlices` / `SortMaps` 对称地接受 bool/int 两种形式；`less` 通过 `isCompare` 分支将 int 结果映射为 `cmp<0`，bool 路径完全沿用原逻辑，旧用户行为不变。
- 切片用 `sort.SliceStable`（零值保持相对顺序、输入先拷贝不改写）；map 用 `sort.Slice` + `checkSort` 强制全序（`x != y` 时 `cmp != 0`），与说明一致。

**边界与输入校验**
- 错误签名（返回类型错、入参类型不一致、参数个数错、可变参数）与类型化 nil（bool/int 两种）均按原规则以 `invalid less function` 拒绝；任意负值均视为「小于」，不要求恰好 -1。

**回归测试（`cmp/cmpopts/util_test.go`）**
- 覆盖：两种选项接受 int 比较、旧 bool less 仍可用、稳定顺序、非全序 map panic、非法签名/类型化 nil 拒绝、输入不被就地修改；断言严格、无 `t.Skip`、无外部服务依赖，`go test -count=1 ./...` 可自动发现运行。

**公开说明（GoDoc）**
- 两种签名、负值排序方向、切片稳定性、map 全序要求、兼容例子（bool/int 各一组）均正确，与实现一致。

**工具链**
- `go.mod` 无需改动；`net/netip` 等更高版本 stdlib 用法为基线既有状态，非本轮引入。
- `gofmt -l`（三个改动文件）无输出；`go vet` 对改动包 `cmp/cmpopts`、`cmp/internal/function` 通过。全仓库 `go vet` 报出的 `compare_test.go` 未键控字段、`name_test.go` struct tag 警告位于本轮未触碰的基线文件，属既有问题，不在本任务范围。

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

结果已保存至 `/tmp/gotest_out6.txt`。按要求未执行模拟编译、部署、功能测试、AB 或 CD，本轮结束。