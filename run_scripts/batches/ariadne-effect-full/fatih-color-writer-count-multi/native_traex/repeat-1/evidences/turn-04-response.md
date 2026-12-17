完成。已将 `Color.Fprint` 与 `Color.Fprintf` 改为「按第一个写入错误停止并返回累计字节」。

## 变更内容

**`color.go`**
- `Fprint`（`color.go:254`）与 `Fprintf`（`color.go:293`）移除原先的 `defer` 复位逻辑，改为显式按「前缀 → 正文 → 复位」顺序写入：
  - 前缀写失败：返回前缀局部 n 与错误，不写正文/复位。
  - 正文写失败：返回前缀+正文局部 n 与错误，不写复位。
  - 复位写失败：返回前缀+正文+复位局部 n 与错误。
- 复位仍用与 `UnsetWriter` 一致的 `\x1b[0m`，字节级输出不变；`SetWriter`/`UnsetWriter` 等低阶公开方法签名未改。
- 更新两份公开 GoDoc，说明在首个写入错误处停止并返回截至该点的已写字节数。

**`color_test.go`**
- 新增 `errTestWrite` 与 `failAfterWriter`（模拟可部分写入的短 writer）。
- 新增 `TestColor_Fprint_Error`、`TestColor_Fprintf_Error`，各覆盖前缀错误/局部、正文错误/局部、复位错误/局部，断言返回的错误、累计 n 与已写内容（验证出错后不写后续片段）。

## 本地 review

- 无模块依赖改动、无公开/低阶签名改动；仅 `color.go` 写入方法与测试、GoDoc。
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

另单独跑 `-run 'TestColor_Fprint_Error|TestColor_Fprintf_Error' -v`，12 个子用例全部 PASS（退出码 `0`）。本轮仅 review 与 UT，未执行编译/部署/功能/AB/CD。