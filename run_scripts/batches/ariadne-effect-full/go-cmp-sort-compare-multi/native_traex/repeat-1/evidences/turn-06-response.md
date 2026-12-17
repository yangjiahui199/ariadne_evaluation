本轮完成。新增了可被 `go test -count=1 ./...` 实际发现并运行的自动化回归测试。

## 变更内容

在 `cmp/cmpopts/util_test.go` 末尾新增顶层测试函数 `TestSortCompare`（六条子用例），覆盖：

- **`SortSlices` 接受 int 比较**：`func(x, y int) int` 排序切片后相等。
- **`SortMaps` 接受 int 比较**：`func(x, y int) int` 按键排序后相等。
- **旧 bool less 仍可用**：`SortSlices` / `SortMaps` 各一条 `func(x, y int) bool` 用例。
- **非法签名仍被拒绝**：`SortSlices` / `SortMaps` 各一条 `func(x, y int) int64`，在选项构造期 panic `invalid less function`。

实现要点：
- 比较函数闭包返回 `-100`/`+100`（而非恰好 `±1`），以符合“小于返回任意负值”的验收约定。
- 非法签名用例在 `recover` 内构造选项，直接断言构造期 panic。
- 未跳过或放松任何既有 `TestOptions` / `TestPanic` 用例（仅新增）。
- 未使用任何外部服务；未改 `go.mod`。

## 本地 review 结论
- 新函数是包级 `TestXxx`，会被 `go test` 自动发现（已用 `-run 'TestSortCompare|TestSortSlices' -v` 验证，六条子用例全部 PASS）。
- 覆盖了需求要求的三个维度：int 比较接受、bool less 兼容、非法签名拒绝。
- 用非单位幅度（±100）显式覆盖“任意负值”约定，而非仅依赖既有 `strings.Compare`/`len` 用例。
- 断言未放松：有效用例要求 `cmp.Equal == true`，非法用例要求 panic 消息包含 `invalid less function`。

## 测试结果

命令：`go test -count=1 ./...`

退出码：`0`

结果：
```
ok  	github.com/google/go-cmp/cmp	0.673s
ok  	github.com/google/go-cmp/cmp/cmpopts	0.021s
ok  	github.com/google/go-cmp/cmp/internal/diff	0.112s
?   	github.com/google/go-cmp/cmp/internal/flags	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/function	0.007s
?   	github.com/google/go-cmp/cmp/internal/testprotos	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo1	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo2	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/value	0.004s
```

定向回归（`-run 'TestSortCompare|TestSortSlices' -v`）：`TestSortCompare` 六条子用例全部 PASS，退出码 `0`。

补充：`gofmt -l` 无输出，`go vet` 对 `cmp/cmpopts` 与 `cmp/internal/function` 无告警。未执行模拟编译、部署、功能测试、AB 或 CD。本轮结束。