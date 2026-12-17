本轮完成。让 `Fprint` 与 `Fprintf` 都按第一个写入错误停止，并传播含该次局部写入的累计字节数。

## 变更内容

**`color.go`**
- `Fprint`（`color.go:259`）与 `Fprintf`（`color.go:311`）改为显式顺序写入三段：前缀 `c.format()` → 正文 → 复位 `\x1b[0m`。
  - 每段写入后检查 `err`，一旦出错立即返回，不再写后续片段。
  - 返回的 `n` 累计到出错段为止，其中失败段的局部字节数由 `fmt.Fprint`/`fmt.Fprintf` 从 `w.Write` 的返回值透传。
  - 禁用颜色时仍直接返回正文，不计前缀/复位。
- 移除不再使用的 `countWriter` 助手类型。
- 更新两个方法的公开 GoDoc，说明「遇到首个写错误即停止，且 n 包含失败写的局部字节」。

**`color_test.go`**
- 新增 `failWriter`：第 N 次写入返回局部字节 + 错误，并记录写入次数。
- 新增 `TestColor_Fprint_ErrorPropagation`、`TestColor_Fprintf_ErrorPropagation`：分别覆盖「前缀失败 / 正文失败 / 复位失败」三档，断言返回 `n` 含局部字节、且错误后不再产生后续写入（校验 `calls`）。

## 本地 review 结论

- 成功路径输出字节与之前完全一致：前缀用 `c.format()`、复位用 `\x1b[0m`，与 `SetWriter`/`UnsetWriter` 原本写出的内容相同。
- 低阶公开方法 `SetWriter`/`UnsetWriter` 签名与行为保持不变，仅 `Fprint`/`Fprintf` 不再依赖它们；兼容性不受影响。
- 未改依赖，未碰 `go.mod`/`go.sum`。
- `gofmt -l` 无输出，格式干净。

## 测试命令与结果

命令：
```
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...
```

- 退出码：`0`
- 结果：`ok  github.com/fatih/color  0.004s`