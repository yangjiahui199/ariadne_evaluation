完成。

本轮 implement 阶段已按任务要求完成并核验通过：

**实现内容（todo-7 / req-7）**
- 生产代码无需改动：`SortSlices`/`SortMaps` 的入口校验 `if !(isLess || isCompare) || vf.IsNil()` 与 `function.IsType`（`Less`=`func(T,T) bool`、`Compare`=`func(T,T) int`）已同时拒绝错误签名与类型化 nil 函数。
- 在 `cmp/cmpopts/util_test.go` 的 `TestPanic` 中补充输入校验用例：`SortSlices` 与 `SortMaps` 对 `func(T) bool`、`func(T,T) string`、可变参数 `func(...int) bool`、非函数类型均仍 `panic("invalid less function")`，与已有类型化 nil 用例一起锁定校验不被削弱；现有 `func(T,T) bool` 用户不受影响。

**核验结果**
- `gofmt` 无差异。
- `go test -count=1 ./...` 退出码 0，全部包 `ok`（命令、退出码、结果已存 `artifacts/dev-flow/implementations/logs/ut.log`）。
- 重算快照：`source` 不变 `59af5bbc…`（本轮仅改测试），`test=d8358543…`、`review=a9cd4986…`。
- 四项实现门禁全部 passed，产物已更新：`implementation.json`、`gate.json`、`source.json`、`input.json`、`changes.diff`、`changes.jsonl` 及 `logs/review.log`。
- 仅执行 review + UT，未执行编译/部署/功能/AB/CD。

固定结果已原子写入 `artifacts/dev-flow/implementations/result.json`：`{"conclusion": "succeeded"}`。