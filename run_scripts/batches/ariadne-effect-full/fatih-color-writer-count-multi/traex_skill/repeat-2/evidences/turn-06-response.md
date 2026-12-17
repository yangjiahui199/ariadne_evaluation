完成本轮。

## 新增回归（`color_test.go`）

新增 `TestColor_FprintFprintf_Bytes`，覆盖本需求的字节计数行为，全部由 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 实际发现并运行：

- **两个打印入口**：`Fprint` 与 `Fprintf`（含复杂格式 `"%s=%02d"` 与 UTF-8 多字节「雪」「水」）。
- **启用颜色**：断言输出含前缀+正文+复位、且 `n == b.Len() == len(前缀+正文+复位)`（按字节，不按字符）。
- **关闭颜色**：断言输出等于纯正文、`n == len(正文)`。
- **写入每阶段错误**：由上一轮已加的 `TestColor_FprintFprintf_WriteError` 覆盖（前缀/正文/复位 3 个位置、两个入口），本轮未削弱。

未跳过旧用例、未放松断言、无真实外部服务。

## 本地 review 结论

- 范围合规：仅改 `color_test.go`（相关测试），`go.mod`/`go.sum` 未变，未改低阶公开方法签名。
- 断言严格：同时校验输出内容与返回字节数，错误路径校验原错误、累计字节与停止写入。

## 单元测试

命令：
```
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...
```

退出码：`0`

结果：
```
ok  	github.com/fatih/color	0.004s
```

单独运行 `-run 'TestColor_FprintFprintf' -v` 确认新回归被实际执行并通过。本轮只做 review 与 UT，未执行模拟编译、部署、功能测试、AB 或 CD。