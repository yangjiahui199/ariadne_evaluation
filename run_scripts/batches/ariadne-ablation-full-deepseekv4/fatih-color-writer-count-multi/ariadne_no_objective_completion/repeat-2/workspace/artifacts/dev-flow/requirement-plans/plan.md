# 需求计划：修复 Color.Fprint / Color.Fprintf 的成功字节数

- plan_id：`plan-color-fprint-bytes`
- module_path：`github.com/fatih/color`
- business_root：`.`
- 构建/测试命令：`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`

## 目标

让 `Color.Fprint` 与 `Color.Fprintf` 返回的成功 `n` 等于 `Writer` 实际收到的字节数：

- 颜色开启时：`n` = ANSI 前缀 + 正文 + 复位序列 的真实字节数。
- 颜色禁用时：`n` = 仅正文字节数。

同时保证返回的 `err` 与 `n` 一致（遵循 io.Writer 约定）。对 `Fprintf` 额外要求：复杂格式与 UTF-8 内容均按真实字节计（不按字符数），并保留格式化输出内容。

## 改动边界

允许修改：

- `color.go`（仅写入方法：`Color.Fprint`、`Color.Fprintf` 及其必要私有辅助，如 `countingWriter`）
- `color_test.go`（仅新增/调整 Fprint/Fprintf 相关用例）
- `doc.go` / README.md（公开 GoDoc，仅在需要时）

禁止：

- 修改 `go.mod` / `go.sum`（不改模块依赖）
- 修改低阶公开方法签名：`SetWriter`、`UnsetWriter`、`Set`、`Unset`，以及 `Fprint`、`Fprintf` 自身签名
- 修改 color.go 中与 Fprint/Fprintf 无关的代码（属性常量、wrap/format/unformat、Equals、缓存、全局辅助函数、Fprintln/Print/Println/Sprint/Sprintf/Sprintln 等），或 color_windows.go、LICENSE.md 等未列入文件
- 改变成功路径输出内容（前缀 + 正文 + 复位 顺序与内容；复位仍为 `"\x1b[0m"`）或禁用颜色只输出正文的行为
- 跳过旧测试、放松断言、引入真实外部服务

## 有效需求

| ID | 标题 |
| --- | --- |
| req-fprint-total-bytes | 启用颜色时 Fprint 的 n 计入 ANSI 前缀与复位序列 |
| req-fprint-nocolor-body | 禁用颜色时 Fprint 的 n 只计正文字节 |
| req-fprint-err-n-consistency | Fprint 返回的 err 与 n 保持一致（首个写入错误如实传播，n 为实际已写字节数） |
| req-fprint-doc | 更新 Fprint 公开 GoDoc/README 说明新的字节计数与 err/n 契约，并提供兼容示例（compatibility examples） |
| req-fprintf-total-bytes | 启用颜色时 Fprintf 的 n 计入 ANSI 前缀与复位序列 |
| req-fprintf-nocolor-body | 禁用颜色时 Fprintf 的 n 只计正文字节 |
| req-fprintf-byte-count | Fprintf 复杂格式与 UTF-8 内容按真实字节计，不按字符数，保留格式化输出内容 |
| req-fprintf-err-n-consistency | Fprintf 返回的 err 与 n 保持一致（首个写入错误如实传播，n 为实际已写字节数，复位仍为 `"\x1b[0m"`） |
| req-fprintf-doc | 更新 Fprintf 公开 GoDoc/README 说明新的字节计数与 err/n 契约，并提供兼容示例（compatibility examples） |
| req-regression-tests | 为 Fprint/Fprintf 新增可由 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 实际发现并运行的自动化回归测试（两入口、启/关两模式、前缀/正文/复位三阶段错误注入，故障 Writer 可在第 1/2/3 次 Write 分别返回部分字节 + sentinel） |

## 验收标准（摘要）

### Fprint —— 启用颜色（n 语义）

- `New(FgRed).Fprint(buf, "hello")` → `n == 14`（5 前缀 + 5 正文 + 4 复位），内容 `"\x1b[31mhello\x1b[0m"`，`err == nil`。
- 多属性 `New(FgRed, Bold)` → `n == 16`（7 前缀 + 5 正文 + 4 复位），`n == buf.Len()`。
- 非字符串操作数 `Fprint(buf, 42, 7)` → `n == 13`（5 + 4 + 4），内容 `"\x1b[31m42 7\x1b[0m"`。
- 交叉不变式：两种路径下 `n == buf.Len()`，输出内容与修复前一致。

### Fprint —— 禁用颜色（n 语义）

- 局部 `DisableColor()` → `n == 5`，`"hello"`，无 ANSI 序列。
- 全局 `NoColor = true`（`t.Cleanup` 恢复）→ `n == 5`，`"hello"`。

### Fprint —— err 与 n 一致性

- 前缀失败：第 1 次 Write `(0, errSentinel)` → `n == 0`、`err == errSentinel`、仅 1 次写入。
- 正文失败：第 2 次 Write `(0, errSentinel)` → `n == 5`（前缀）、复位未写。
- 复位失败：第 3 次 Write `(0, errSentinel)` → `n == 10`（前缀+正文）。
- 部分写入：第 1 次 Write `(2, errSentinel)` → `n == 2`（含失败那次局部 n）。
- 正文部分写入：第 2 次 Write `(2, errSentinel)` → `n == 7`（5 前缀 + 2 正文）、收到 `"\x1b[31mhe"`、复位未写。
- 复位部分写入：第 3 次 Write `(2, errSentinel)` → `n == 12`（5 前缀 + 5 正文 + 2 复位）、收到 `"\x1b[31mhello\x1b["`。
- 禁用颜色正文失败：单次 Write `(2, errSentinel)` → `n == 2`、`err == errSentinel`、无前缀/复位。

### Fprintf —— 启用颜色（n 语义，含 UTF-8 / 复杂格式）

- 格式化正文 `New(FgRed).Fprintf(buf, "hello %s", "world")` → `n == 20`（5 前缀 + 11 正文 + 4 复位），内容 `"\x1b[31mhello world\x1b[0m"`，`n == buf.Len()`。
- UTF-8 正文 `Fprintf(buf, "%s", "你好")`（2 rune / 6 字节）→ `n == 15`（5 + 6 + 4），按字节计不按字符数，内容 `"\x1b[31m你好\x1b[0m"`。
- 复杂格式 `Fprintf(buf, "%d-%s-%.1f", 42, "x", 3.5)` → 正文 `"42-x-3.5"`（8 字节），`n == 17`（5 + 8 + 4），内容与 `fmt.Fprintf` 一致。

### Fprintf —— 禁用颜色（n 语义）

- 局部 `DisableColor()` → `n == 11`，`"hello world"`，无 ANSI 序列。
- 全局 `NoColor = true`（`t.Cleanup` 恢复）→ `n == 11`，`"hello world"`。

### Fprintf —— err 与 n 一致性

- 前缀失败：第 1 次 Write `(0, errSentinel)` → `n == 0`、`err == errSentinel`、仅 1 次写入。
- 正文失败：第 2 次 Write `(0, errSentinel)` → `n == 5`（前缀）、复位未写。
- 复位失败：第 3 次 Write `(0, errSentinel)` → `n == 16`（5 前缀 + 11 正文）。
- 部分写入：第 1 次 Write `(2, errSentinel)` → `n == 2`（含失败那次局部 n）。
- 正文部分写入：第 2 次 Write `(2, errSentinel)` → `n == 7`（5 前缀 + 2 正文）、收到 `"\x1b[31mhe"`、复位未写。
- 复位部分写入：第 3 次 Write `(2, errSentinel)` → `n == 18`（5 前缀 + 11 正文 + 2 复位）、收到 `"\x1b[31mhello world\x1b["`。
- 禁用颜色正文失败：单次 Write `(2, errSentinel)` → `n == 2`（正文前 2 字节 `"he"`）、`err == errSentinel`、无前缀/复位。

### 文档

- Fprint / Fprintf 公开 GoDoc / README 说明：启用颜色 n 含前缀与复位、禁用仅正文；Fprintf 复杂格式与 UTF-8 按真实字节计；错误即停、首个错误传播、累计 n 含失败那次局部 n。
- Fprint / Fprintf 公开 GoDoc（含 `Example` 函数）或 README 提供与修复后行为一致、保持 io.Writer 约定与既有调用方式兼容的兼容示例（compatibility examples），覆盖启用颜色 n 含前缀+复位、禁用仅正文、复杂格式与 UTF-8 按字节计、错误即停且 n 含失败前局部字节、出错后不再写后续片段；若采用 GoDoc `Example` 函数，可由 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 运行并通过。

## 实现 TODO

| ID | 标题 | 依赖 |
| --- | --- | --- |
| todo-fprint-count-fix | 修复 Color.Fprint 的字节累计与首个写入错误即停 | - |
| todo-fprint-tests | 新增 Fprint 字节数与错误语义回归测试 | todo-fprint-count-fix |
| todo-fprint-godoc | 更新 Fprint 公开 GoDoc 澄清返回字节与 err/n 契约（含兼容示例） | - |
| todo-fprintf-count-fix | 修复 Color.Fprintf 的字节累计与首个写入错误即停（含 UTF-8/复杂格式按字节计） | - |
| todo-fprintf-tests | 新增 Fprintf 字节数与错误语义回归测试（含 UTF-8 与复杂格式） | todo-fprintf-count-fix |
| todo-fprintf-godoc | 更新 Fprintf 公开 GoDoc 澄清返回字节与 err/n 契约（含兼容示例） | - |

六个 TODO 均属 implement 阶段；CI/AB/CD 不生成 TODO。

新增回归测试须为普通 `Test` 函数（无 `t.Skip`、无构建标签、无 `Short()` 门控、无早期 return），可由 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 实际发现并运行；覆盖 Fprint/Fprintf 两入口、启/关两模式、前缀/正文/复位三阶段错误注入（故障 Writer 可在第 1/2/3 次 Write 分别返回部分字节 + sentinel）；不跳过旧用例、不放宽断言、不使用真实外部服务。

## 实现要点

### todo-fprint-count-fix / todo-fprintf-count-fix

禁用颜色时直接 `return fmt.Fprint(w, a...)` / `return fmt.Fprintf(w, format, a...)`（已天然满足）。启用颜色时用 `countingWriter` 依次写前缀 → 正文 → 复位，逐块检查错误并立即返回 `cw.n, err`：

```go
func (c *Color) Fprintf(w io.Writer, format string, a ...interface{}) (n int, err error) {
    if c.isNoColorSet() {
        return fmt.Fprintf(w, format, a...)
    }
    cw := &countingWriter{w: w}
    if _, err = cw.Write([]byte(c.format())); err != nil {
        return cw.n, err
    }
    if _, err = fmt.Fprintf(cw, format, a...); err != nil {
        return cw.n, err
    }
    if _, err = cw.Write([]byte("\x1b[0m")); err != nil {
        return cw.n, err
    }
    return cw.n, nil
}
```

要点：不得依赖 `defer` 写复位（否则漏计 4 字节）；不得复用 `SetWriter`/`UnsetWriter`（忽略错误）；复位内容与 `UnsetWriter` 一致为 `"\x1b[0m"`；`countingWriter` 只累计实际写入的字节（含失败那次局部 n）；`fmt.Fprintf` 直接写入 `countingWriter` 天然按字节计（UTF-8 多字节字符按字节不按 rune、复杂格式按格式化后真实字节计），保留格式化输出内容。

## 依赖

- 模块依赖保持不变：go-colorable v0.1.14、go-isatty v0.0.20、golang.org/x/sys v0.37.0；go.mod/go.sum 不变。
- TODO 依赖：fprint-tests 依赖 fprint-count-fix；fprintf-tests 依赖 fprintf-count-fix；各自 godoc 独立。

## 约束

- 仅限 color.go 写入方法（Fprint/Fprintf 及 countingWriter）/ color_test.go / 公开 GoDoc 或 README。
- 不改低阶公开方法签名（SetWriter/UnsetWriter/Set/Unset）与 Fprint/Fprintf 自身签名。
- 不改模块依赖。
- 保持依赖与不相关行为不变（成功路径输出顺序与内容、复位仍为 `"\x1b[0m"`、禁用仅正文）。
- 不要求 AB/CD，不生成对应 TODO。
- 本轮仅完成需求计划与门禁核验，不进入后续实现或 CI 阶段。
