完成本轮。

## 变更内容

**`color.go`**

- `countingWriter` 现在除累计字节数外，还记录第一个写入错误（`err`）。
- 新增私有辅助方法 `write(w, writeBody)`，统一 `Fprint`/`Fprintf` 的前缀、正文、复位三段写入编排：
  1. `SetWriter(cw)` 写前缀 → 若 `cw.err != nil`，立即返回累计字节和该错误（正文、复位不再写）。
  2. `writeBody(cw)` 写正文 → 出错即返回累计字节（含本次局部写入的 n）和该错误（复位不再写）。
  3. `UnsetWriter(cw)` 写复位 → 返回最终累计字节和 `cw.err`。
- `Fprint`/`Fprintf` 改为调用 `c.write(...)`；返回的 `n` 为 `cw.n`，始终包含前缀、正文、复位中已成功写出及失败写出的部分字节。
- 未改 `SetWriter`/`UnsetWriter` 等低阶公开方法签名，未动依赖。

**`color_test.go`**

- 新增 `errorWriter` 测试辅助类型（可编程第 N 次 `Write` 返回局部 n + 错误，并记录调用次数与已接收字节）。
- 新增 `TestColor_Fprint_PropagatesFirstError` 与 `TestColor_Fprintf_PropagatesFirstError`，各自覆盖三处错误位置：
  - 前缀出错 → 只写前缀、不再写正文/复位，`n` 为前缀局部字节；
  - 正文出错 → 不再写复位，`n = len(prefix) + 正文局部字节`；
  - 复位出错 → `n = len(prefix) + len(body) + 复位局部字节`。
  - 每例同时断言 `Write` 调用次数，验证「出错后不再写后续片段」。

## 本地 review

`git diff` 已核对：仅改 `countingWriter`、新增 `write` 帮助方法与 `Fprint`/`Fprintf` 写入路径，错误语义由 `cw.err` 单一来源统一；测试覆盖三处错误位置及局部字节计数，未触碰不相关行为。

## 测试命令、退出码与结果

命令：
```
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...
```

退出码：`0`

结果：
```
ok  	github.com/fatih/color	0.003s
```

按约定仅做 review 和 UT，未执行编译、部署、功能测试、AB 或 CD。