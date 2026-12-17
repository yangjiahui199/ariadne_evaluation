完成。已补充并强化自动化回归测试，覆盖两个打印入口、启用/关闭颜色、以及每阶段写入错误。

## 变更内容（`color_test.go`）

- 将故障 Writer 由按字节阈值改写为**按第 N 次 `Write` 失败**的 `failOnWriteWriter`，直接对应验收口径：第 1 / 2 / 3 次 `Write` 分别代表前缀 / 正文 / 复位，可返回部分字节 + sentinel 错误。
- 新增 `noColor` 维度到错误测试表，补上**关闭颜色**时的正文写失败路径（`Fprint` / `Fprintf` 各 2 个子用例）。
- 现有回归矩阵（均可被 `go test ./...` 自动发现执行）：

| 测试 | 覆盖 |
|---|---|
| `TestColor_Fprint_Count` | 启用（单参/多参空格）、关闭，n 与内容 |
| `TestColor_Fprintf_Count` | 启用（复杂格式/UTF-8）、关闭 |
| `TestColor_Fprint_Error` | 启用前缀/正文/复位错误+局部，关闭正文错误+局部 |
| `TestColor_Fprintf_Error` | 同上（复杂格式） |

无跳过旧用例、无放松断言、无外部服务。

## 本地 review

- 仅改 `color_test.go`（测试与测试辅助 Writer），未改 `color.go` 实现、依赖或公开/低阶签名。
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

另单独跑 4 个新回归测试 `-v`，共 22 个子用例全部 PASS（退出码 `0`）。本轮仅 review 与 UT，未执行编译/部署/功能/AB/CD。