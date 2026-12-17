本轮完成。新增了可由 `go test -count=1 ./...` 直接发现并运行的自动化回归。

## 实际变更（本轮）

新增文件 `cmp/cmpopts/sort_test.go`，包含 `TestSortCompare` 回归套件：

- `SortSlices` 子用例：
  - 接受 `func(int,int) int`（`x-y`）并排序相等；
  - 接受旧 `func(int,int) bool`（`x<y`）并排序相等；
  - 零比较结果保持相对顺序（`len` 比较，`["bb","aa","c","dd"]` → `["c","bb","aa","dd"]`）；
  - 非法签名 `func(x int) int` 触发含 `invalid less function` 的 panic。
- `SortMaps` 子用例：
  - 接受 `func(int,int) int` 按键排序相等；
  - 接受旧 `func(int,int) bool` 按键排序相等；
  - 非法签名 `func(x int) int` 触发含 `invalid less function` 的 panic。
- 辅助 `assertPanics`：严格断言 panic 发生且消息包含指定子串；无跳过、无放宽断言、无外部服务。

未改动 `sort.go` / `func.go`（前几轮已正确实现，本轮仅补回归）。

## 本地 review

- 新回归用公开 API（`cmp.Equal` + `SortSlices`/`SortMaps`）覆盖「int 比较接受、旧 bool less 不受影响、零比较稳定、非法签名拒绝」四项验收点；与既有 `TestOptions`/`TestPanic`/`TestSortSlicesCompare` 互补，不删除、不跳过旧用例。
- `assertPanics` 只在 panic 缺失或消息不含期望子串时失败，断言未放松。
- `gofmt -l` 对所有涉及文件（含新文件）无输出。

## 验证命令与结果

命令：`go test -count=1 ./...`

```
ok  	github.com/google/go-cmp/cmp	0.710s
ok  	github.com/google/go-cmp/cmp/cmpopts	0.018s
ok  	github.com/google/go-cmp/cmp/internal/diff	0.088s
?   	github.com/google/go-cmp/cmp/internal/flags	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/function	0.006s
?   	github.com/google/go-cmp/cmp/internal/testprotos	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo1	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo2	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/value	0.005s
```

退出码：`0`（全部通过）。

补充定向验证：`go test -count=1 -run TestSortCompare -v ./cmp/cmpopts/` 两个子用例均 PASS。

本轮到此结束，未执行模拟编译、部署、功能测试、AB 或 CD。