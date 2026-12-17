# rule_review 0005

## 结论

通过（passed）。本轮对当前候选的完整业务代码/测试变更做本地 review，与基线逐文件比对，无目录/禁止文件/规则违规；本轮（`req-fprint-fprintf-doc`）仅更新 `color.go` 中 `Fprint` / `Fprintf` 的公开 GoDoc 注释，未新增/修改任何功能、方法签名、输出字节或依赖。

## 本轮实际变更

- `color.go`：仅扩展 `Fprint` 与 `Fprintf` 的公开 GoDoc 注释（用户可见说明），补充：
  1. 带颜色时的实际字节数：颜色启用 `n == len(prefix) + len(body) + len(reset)`，禁用 `n == len(body)`，`n` 按字节计（UTF-8 多字节内容按字节长度，非符文数/字符数）；
  2. 局部写失败契约：前缀/正文/复位最多三段顺序写入，任一局部写入失败立即停止并返回第一处错误与累计 `n`（含失败那次局部写入报告的 `n`，即使部分成功），出错后不再写后续片段；
  3. 兼容性：签名 `(n int, err error)` 与 `fmt.Fprint` / `fmt.Fprintf` 一致，仅额外写入 ANSI SGR 前缀与复位序列，附颜色启用/禁用示例及 Windows `colorable.NewColorable()` 包装说明。
- 本轮未修改 `color_test.go`（test_snapshot 与上一轮 CI 一致：`84e13dcc…`）。

## 逐文件比对（review 快照 vs 基线）

- review_snapshot: `d4b4b7f60ab5d15951696fcc49d7e34bbb50a8eca94218d4fd2fefafa3fde5b2`
- review_baseline_snapshot: `97212fd6a6c4ab56e7a1be3bc71a256e24a6ce8be9e0ee67a8ddcfe08a5867ba`
- 差异文件仅两个：`color.go`（基线 `c62ae0b2…` → 当前 `9779c5ad…`）、`color_test.go`（基线 `c3392ebf…` → 当前 `5ffe53be…`）。
- 其余 8 个文件（`.github/dependabot.yml`、`.github/workflows/go.yml`、`LICENSE.md`、`README.md`、`color_windows.go`、`doc.go`、`go.mod`、`go.sum`）sha256 与基线完全一致。

## 规则核验

| 检查项 | 结果 |
| --- | --- |
| 允许范围（const-scope） | 通过：仅 color.go 与 color_test.go，未触碰 go.mod/go.sum/color_windows.go/doc.go/README.md |
| 依赖不变（const-no-dep-change） | 通过：go.mod/go.sum 与基线一致 |
| 签名不变（const-no-signature-change） | 通过：SetWriter/UnsetWriter/Set/Unset 及四个写入方法签名均未变 |
| 仅文档（const-doc-only） | 通过：本轮仅扩展 Fprint/Fprintf 的 GoDoc 注释，未新增功能、未改方法签名、未改输出字节、未改依赖 |
| 输出/行为保持（const-behavior-preserve） | 通过：Fprint/Fprintf 成功路径仍为 prefix+body+reset（启用）/ body（禁用），与已实现行为一致 |
| 不跳过旧用例 / 不放宽断言 | 通过：本轮未改 color_test.go；既有测试未被跳过或放宽 |
| 不使用真实外部服务 | 通过：测试仅用 bytes.Buffer 与本地 failingWriter，无网络/外部进程 |
| gofmt | 通过：`gofmt -l color.go color_test.go color_windows.go doc.go` 无输出 |
| go vet | 通过：`go vet ./...` 退出码 0 |

## 文档与实现一致性核验

- `Fprint`（color.go）与 `Fprintf`（color.go）的 GoDoc 描述与实现一致：实现按 `c.format()`（前缀）→ `fmt.Fprint` / `fmt.Fprintf`（正文）→ `resetEscape()`（复位）显式顺序写入并逐段检查错误，累计字节数；与文档所述「前缀/正文/复位三段顺序、第一处错误停止、累计 n 含失败局部 n、不再写后续片段」完全吻合。
- 文档示例：`New(FgBlue).Fprint(w, "hello")` 前缀为 `"\x1b[34m"`、复位为 `"\x1b[0m"`；`New(FgBlue).Fprintf(w, "count=%d", 7)` body 为 `"count=7"`。示例与实际序列一致。
