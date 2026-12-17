完成本轮。

## 行为确认（`color.go`）

`Fprint` / `Fprintf` 已按要求：依次写前缀、正文、复位三段，每段用 `fmt` 返回的真实 `n` 累加；一旦某段返回错误，立即返回该累计字节数和原错误，不再写后续片段。因此：

- 第 1 段（前缀）失败 → 返回前缀局部写入的 n，不写正文/复位。
- 第 2 段（正文）失败 → 返回 前缀+正文局部写入 的 n，不写复位。
- 第 3 段（复位）失败 → 返回 前缀+正文+复位局部写入 的 n。

低阶公开方法 `SetWriter` / `UnsetWriter` 未改动，接口保持兼容。

## 本轮新增（`color_test.go`）

- 新增 `errWriter`：在第 `failOn` 次 `Write` 返回 1 字节局部写入 + sentinel 错误。
- 新增 `TestColor_FprintFprintf_WriteError`：对 `Fprint` 与 `Fprintf` 分别在 phase 1/2/3 三个错误位置断言「原错误被传播、`n == `实际写入字节、`Write` 调用次数 == phase（即出错后停止）」。

## 本地 review 结论

- 范围合规：仅改 `color.go` 写入方法与相关 `color_test.go`；`go.mod`/`go.sum` 未变；低阶公开方法签名未变。
- 测试不跳过旧用例、不放松断言，无外部服务依赖。

## 单元测试

命令：
```
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...
```

退出码：`0`

结果：
```
ok  	github.com/fatih/color	0.003s
```

另单独运行新用例 `TestColor_FprintFprintf_WriteError`，通过。本轮只做 review 与 UT，未执行模拟编译、部署、功能测试、AB 或 CD。