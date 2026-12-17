# rule_review 报告（本地 review，attempt 0002）

- 阶段：rule_review（对 implement 落地变更的规则/范围/兼容性 review）
- 范围基线：`artifacts/dev-flow/worktree/baseline.json`（baseline_snapshot=`97212fd6a6c4ab56e7a1be3bc71a256e24a6ce8be9e0ee67a8ddcfe08a5867ba`）
- 当前 source 快照：`c87c12981bc4a0869c9971512ea4f76399531134a37bb1d0bf83c2c7dc3e13d3`
- 当前 test 快照：`1d742972befa49aa14e3ed219d1dbe401d0a8e088089ef051f5495ca5279754b`
- 当前 review 快照：`8c75d8aece99ee5a7bab55b133865850f7ab6fbde2ac5cf4ce2e4791ec082de0`
- 本轮结论：**规则 review 通过（无规则违规）**。

## 1. 变更内容

- `color.go`：`Fprintf` 改为用 `countingWriter`（上一轮已为 `Fprint` 引入的未导出计数 Writer）包裹传入 `w`，`SetWriter`/`UnsetWriter` 写入前缀/复位后返回 `cw.n`。仅 `Fprintf` 方法体改变，未新增导入、未改其它方法；`Fprint` 的既有修复保持不变。
- `color_test.go`：新增 `TestFprintfByteCount`，覆盖启用（简单格式、多参数、宽度/精度、UTF-8）与禁用（NO_COLOR / 全局 NoColor / DisableColor / UTF-8）场景，断言返回 `n` 与 `bytes.Buffer` 内容。

## 2. 字节计数语义核对（通过）

- 启用颜色（`isNoColorSet()==false`）：`SetWriter` 写入前缀 `"\x1b[31m"`（5 字节），`fmt.Fprintf` 写入格式化正文，`defer` 中 `UnsetWriter` 写入复位 `"\x1b[0m"`（4 字节）；`n = cw.n` = 前缀 + 格式化正文 + 复位。
  - `%s` + `"hi"`：`5 + 2 + 4 = 11`。
  - `%s=%d` + `"hi", 42`：`5 + 5("hi=42") + 4 = 14`。
- 禁用颜色（NO_COLOR 非空 / 全局 `NoColor=true` / `DisableColor()`）：`SetWriter`/`UnsetWriter` 因 `isNoColorSet()` 直接返回，不写前缀与复位，`n = cw.n = len(格式化正文)`（`"hi=42"` → `5`）。
- 复杂格式与 UTF-8 按字节计数：`countingWriter.Write` 累加底层 `Write` 返回的字节数 `n`，`fmt.Fprintf` 自身也以字节返回 `n`，因此多字节内容按字节而非 rune 计。`"%s"` + `"你好"`（6 字节 UTF-8）：`5 + 6 + 4 = 15`，与测试断言一致。格式化语义与输出内容不变——正文仍由 `fmt.Fprintf` 生成，`cw` 只转发字节到 `w`，`err` 仍来自 `fmt.Fprintf`。

## 3. 范围与兼容性核对（通过）

- 变更文件集合为 `{color.go, color_test.go}`，均为允许文件（允许集合 `{color.go, color_test.go, doc.go, README.md}`）；review manifest 相对基线仅这两个文件哈希变化。
- 禁止/无关文件 `go.mod`、`go.sum`、`color_windows.go`、`LICENSE.md`、`README.md`、`doc.go`、`.github/**` 均未变化（`git diff` 为空，manifest 哈希与基线一致）。
- 未新增模块依赖：`color.go` 无新增 import（`io`、`fmt` 等均已有）；`go.mod`/`go.sum` 不变。
- 公开方法签名不变：`Fprintf`、`Fprint`、`SetWriter`、`UnsetWriter`、`Set`、`Unset`、`Fprintln` 签名均未改动；新增的 `countingWriter` 为未导出类型，不构成公开 API 变化。

## 结论

rule_review **通过**：变更在允许范围内，`Fprintf` 字节计数语义正确（含复杂格式与 UTF-8 按字节计数），未改模块依赖与低阶公开方法签名，未越出允许范围。
