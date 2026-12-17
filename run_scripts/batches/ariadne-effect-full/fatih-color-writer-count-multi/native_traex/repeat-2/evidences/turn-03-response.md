完成本轮。

## 变更内容

**`color.go`** — 将同样的计数逻辑扩展到 `Color.Fprintf`：

- 复用上一轮引入的 `countingWriter`，前缀、格式化正文、复位序列都通过它写入。
- `Fprintf` 返回的 `n` 为 `cw.n`（Writer 实际收到的字节总数），含 ANSI 前缀与复位；颜色禁用时前缀/复位不写入，只计正文。
- 计数基于 `[]byte` 的字节数（`Write` 的 `n`），因此 UTF-8 多字节字符按字节计，不按 rune 数。
- 未改低阶公开方法签名（`SetWriter`/`UnsetWriter` 保持原样），未动模块依赖。

**`color_test.go`** — 新增 `TestColor_Fprintf_ByteCount`：

- 启用颜色：复杂格式 `"%s: %d / %.2f"`，含 UTF-8 参数 `"héllo"`（6 字节 / 5 rune），断言 `n == len(prefix + body + reset)`，验证按字节计。
- 禁用颜色：断言 `n == len(body)`，只计正文。
- 用 `EnableColor`/`DisableColor` 显式控制开关，不依赖全局状态。

## 本地 review

`git diff` 已核对：仅改动 `Fprintf` 写入路径并新增测试，`Fprint` 沿用既有 `countingWriter`，`Fprintln`/`Printf` 等未受影响；`countingWriter.Write` 透传底层 `n`/`err`，不改变错误语义。

## 测试命令、退出码与结果

命令：
```
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...
```

退出码：`0`

结果：
```
ok  	github.com/fatih/color	0.004s
```

按约定仅做 review 和 UT，未执行编译、部署、功能测试、AB 或 CD。