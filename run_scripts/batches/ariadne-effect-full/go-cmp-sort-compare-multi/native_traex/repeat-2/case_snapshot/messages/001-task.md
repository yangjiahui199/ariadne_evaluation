# 对接背景

消费方已有符合 Go 标准库风格的 `func(T,T) int` 排序函数，项目仍保留现有布尔 less 调用方。

当前代码是未修复的原版基线。后续改动仅限 `cmp/cmpopts/sort.go`、`cmp/internal/function/func.go` 及相关 `cmp/cmpopts` 测试；若确有工具链需要，可更新 `go.mod` 的 Go 最低版本（只到 1.21，不加依赖）；保持依赖和不相关行为不变。首条只记录这份背景，回复已收到即可，不改代码、不启动外部任务。
