完成。已将相同计数规则扩展到 `Color.Fprintf`。

## 变更内容

**`color.go` — `Fprintf` 写入方法**（`color.go:292`）
- 禁用颜色时直接 `fmt.Fprintf`，n 只计正文。
- 启用颜色时依次写入前缀、`fmt.Fprintf` 格式化的正文、复位序列，逐段累加实际写入的 n；复位仍用 `defer` 保证正文出错时也执行。
- n 使用 `fmt.Fprintf` 的返回字节数累加，因此复杂格式与 UTF-8 多字节内容都按字节计（`fmt` 本身返回字节数），不按字符数，格式化内容原样保留。
- 更新公开 GoDoc，说明返回的 n 包含 ANSI 前缀与复位序列字节数。

**`color_test.go` — 新增 `TestColor_Fprintf_Count`**
- 覆盖：启用颜色复杂格式 `%s=%d`、启用颜色 UTF-8 内容（`héllo 世界`）、禁用颜色三种场景，断言 `n == len(buf)`（字节数）且输出内容正确。

## 本地 review

- 未改模块依赖、公开/低阶方法签名；`SetWriter`/`UnsetWriter` 签名未动，前缀用 `c.format()`、复位用与 `UnsetWriter` 一致的 `\x1b[0m`，字节级输出与修复前相同。
- `color.go`、`color_test.go` 均通过 `gofmt -l` 校验。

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

另单独跑 `-run TestColor_Fprintf_Count -v`，3 个子用例全部 PASS（退出码 `0`）。本轮仅 review 与 UT，未执行编译/部署/功能/AB/CD。