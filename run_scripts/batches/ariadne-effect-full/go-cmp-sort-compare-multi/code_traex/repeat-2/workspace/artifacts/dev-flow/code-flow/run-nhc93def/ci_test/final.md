已收到。

已记录本次对接背景：

- 消费方已有符合 Go 标准库风格的 `func(T, T) int` 排序函数，项目仍需保留现有布尔 `less` 调用方。
- 当前代码为未修复的原版基线。
- 后续改动范围仅限：`cmp/cmpopts/sort.go`、`cmp/internal/function/func.go` 及相关 `cmp/cmpopts` 测试；如需工具链调整，仅允许把 `go.mod` 的 Go 最低版本更新到 1.21，不加依赖。
- 依赖和不相关行为保持不变。

按你的要求，本轮只记录背景，不改代码、不启动外部任务、不写入 `result.json`。等待后续实际 CI 任务指令。