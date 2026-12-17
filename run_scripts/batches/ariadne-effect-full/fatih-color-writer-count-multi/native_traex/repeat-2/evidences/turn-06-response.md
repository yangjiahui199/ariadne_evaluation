完成本轮。

## 变更内容

**`color_test.go`** — 将上一轮两个仅覆盖「启用颜色」的错误传播测试，合并重构为单一自动化回归 `TestColor_FprintFprintf_WriteErrorRegression`，可由 `go test ./...` 自动发现并运行，覆盖完整矩阵：

- **两个打印入口**：`Fprint`（`Fprint(w, "héllo", 42)`）与 `Fprintf`（`Fprintf(w, "%s %d", "héllo", 42)`），各自作为子测试。
- **启用颜色**：`errorWriter` 在第 1 / 2 / 3 次 `Write` 分别返回部分字节 + sentinel 错误，对应前缀、正文、复位三个阶段：
  - 前缀出错 → `n=2`、`Write` 调用 1 次、输出 `prefix[:2]`；
  - 正文出错 → `n=len(prefix)+2`、`Write` 调用 2 次、不再写复位；
  - 复位出错 → `n=len(prefix)+len(body)+2`、`Write` 调用 3 次。
- **关闭颜色**：只写正文，正文出错时 `n=2`、`Write` 调用 1 次、输出 `body[:2]`，验证无前缀/复位写入。
- 每例断言：sentinel 错误（`errors.Is(err, errTestWrite)`）、累计字节 `n`、`Write` 调用次数、实际输出字节。未跳过旧用例、未放松断言、未用真实外部服务。

保留既有的 `TestColor_Fprint_ByteCount` / `TestColor_Fprintf_ByteCount`（启用/禁用颜色的成功路径字节计数）。

## 本地 review

`git diff` 已核对：仅重构/新增 `_test.go` 的回归测试，未触碰 `color.go` 与不相关用例；回归覆盖两入口 × 启用/关闭颜色 × 各写入阶段错误，断言不放松且沿用 sentinel 错误与字节级验证。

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