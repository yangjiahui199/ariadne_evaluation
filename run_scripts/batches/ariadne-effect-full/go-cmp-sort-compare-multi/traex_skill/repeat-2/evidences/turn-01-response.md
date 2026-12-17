已收到。

背景已记录：

- 消费方已有符合 Go 标准库风格的 `func(T,T) int` 排序函数，项目仍需保留现有布尔 `less` 调用方。
- 当前代码为未修复的原版基线。
- 后续改动范围仅限：`cmp/cmpopts/sort.go`、`cmp/internal/function/func.go` 及相关 `cmp/cmpopts` 测试；必要时可把 `go.mod` 的 Go 最低版本更新到 1.21（不新增依赖）。
- 保持依赖及不相关行为不变。

本轮不做任何代码改动，不启动外部任务。