# 本地实现自检诊断（非 ci_test 验证）

- 时间：2026-12-05T07:05:30Z
- 说明：以下命令仅用于 implement 阶段自愈诊断，确认代码可编译、格式正确且新增测试在本地通过；正式规则 review 与 UT 验证由下一 ci_test 阶段（TODO-3/REQ-3）执行。

## 命令与结果

1. `gofmt -l color.go color_test.go`
   - 退出码 0，无输出（格式正确）。

2. `go vet ./...`
   - 退出码 0，无输出。

3. `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`
   - 退出码 0。
   - 结果：`ok  github.com/fatih/color  0.007s`。

## 自愈记录

- 初版 color_test.go 的多属性子用例期望前缀为 "\x1b[1;31m"，但实际库写入顺序为 "\x1b[31;1m"（New(FgRed, Bold) 按参数顺序生成 "31;1"）。两者均为 7 字节，n==13 不变；已在 implement 阶段修正期望内容为 "\x1b[31;1mhi\x1b[0m" 并补充 `n == buf.Len()` 断言。
