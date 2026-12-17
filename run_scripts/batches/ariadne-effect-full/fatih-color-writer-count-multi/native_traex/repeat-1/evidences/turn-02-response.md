完成。已修复 `Color.Fprint` 的成功字节数统计，并完成本地 review 与 UT。

## 变更内容

**`color.go` — `Fprint` 写入方法**（`color.go:254`）
- 禁用颜色时直接 `fmt.Fprint`，n 只计正文，行为不变。
- 启用颜色时分别写入前缀（`c.format()`）、正文、复位序列（`\x1b[0m`，与 `UnsetWriter` 一致），逐段累加实际写入的 n；复位用 `defer` 保证正文出错或 panic 时仍执行，n 通过命名返回值累加。
- 更新了公开 GoDoc，说明返回的 n 包含 ANSI 前缀与复位序列的字节数。

**`color_test.go` — 新增 `TestColor_Fprint_Count`**（`color_test.go:462`）
- 覆盖：启用颜色单参数、启用颜色多非字符串参数（含空格）、禁用颜色三种场景，断言 `n == len(buf)`（即 Writer 实际收到的字节数）且输出内容正确。

## 本地 review

- 未改模块依赖、公开/低阶方法签名；`SetWriter`/`UnsetWriter` 签名未动，复位序列与 `UnsetWriter` 的 `fmt.Fprintf(w, "%s[%dm", escape, Reset)` 完全一致，保证字节级输出与修复前相同。
- 两个改动文件均通过 `gofmt -l` 校验。

## 测试命令与结果

命令：
```
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...
```

退出码：`0`

结果：
```
ok  	github.com/fatih/color	0.004s
```

另单独跑新增用例 `-run TestColor_Fprint_Count -v`，3 个子用例全部 PASS（退出码 `0`）。本轮仅做 review 与 UT，未执行编译/部署/功能/AB/CD。