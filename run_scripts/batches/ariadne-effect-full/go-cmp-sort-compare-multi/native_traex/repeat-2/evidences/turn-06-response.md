完成。新增了可被 `go test -count=1 ./...` 发现并运行的自包含回归，并完成本地 review 与 UT。

## 变更内容（本轮）

新增 **`cmp/cmpopts/sort_test.go`**（`package cmpopts`），单一回归入口 `TestSortOptionsComparisonFunctions`，三个子测试直接覆盖本轮要求：

- **`IntCompare`**：验证 `SortSlices` 与 `SortMaps` 均接受 `func(T,T) int`。比较器 `x - y` 返回的负值不止 `-1`（如 `-3`），顺带验证「小于返回任意负值」约定。
- **`BoolLess`**：验证两个选项仍接受旧 `func(T,T) bool`，旧调用方不受影响。
- **`InvalidSignatures`**：对 `SortSlices`/`SortMaps` 分别拒绝 5 类非法输入——错误入参个数、错误返回类型、入参类型不一致、类型化 nil bool 函数、类型化 nil int 函数；断言 panic 消息含 `invalid less function`。

未跳过任何旧用例、未放宽断言、未使用外部服务。

## Review 结论

- 新文件使用标准 `package cmpopts`，与既有 `util_test.go` 同包，可直接访问 `SortSlices`/`SortMaps`，无导出性障碍。
- 子测试命名用 `#0..#4` 索引（规避 `%T` 中的 `(` 影响 `-run` 正则），闭包同步执行、无循环变量捕获问题（无 `t.Parallel()`）。
- panic 断言通过 `defer + recover` 捕获，逐例检查消息包含 `invalid less function`，与生产实现一致。
- `gofmt -l` 对 4 个改动文件无输出（新文件已 `gofmt -w`）。
- `go.mod` 未改动。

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

另外单独以 `go test -run TestSortOptionsComparisonFunctions -v` 验证过新回归被实际发现并全部 PASS（含 `IntCompare`、`BoolLess`、`InvalidSignatures` 下 10 个用例）。本轮按要求只做了 review 与 UT，未执行模拟编译、部署、功能测试、AB 或 CD。