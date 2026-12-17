# rule_review 报告（本地 review，attempt 0001）

- 阶段：rule_review（对 implement 落地变更的规则/范围/兼容性 review）
- 范围基线：`artifacts/dev-flow/worktree/baseline.json`（baseline_snapshot=`97212fd6a6c4ab56e7a1be3bc71a256e24a6ce8be9e0ee67a8ddcfe08a5867ba`）
- 当前 source 快照：`38c96a79094b1c5007906271828721b52f13f3dbf37ea9fac45f5ab2a5d6fbfe`
- 当前 test 快照：`e12141c6262b7f5fb14e2caf3dff8d30b7e1dee5e51dc0616e819cc3f32f3417`
- 当前 review 快照：`cb1d7ccd5e22408e1d7db3acefee838c8351fec1b3fb80069e178f9e248f8fb2`
- 本轮结论：**规则 review 通过（无规则违规）**。

## 1. 变更内容

- `color.go`：新增未导出类型 `countingWriter`（`Write` 累加底层 `io.Writer` 实际写入字节数）；`Fprint` 改为用 `countingWriter` 包裹传入 `w`，`SetWriter`/`UnsetWriter` 写入前缀/复位后返回 `cw.n`。仅 `Fprint` 方法体改变，未新增导入、未改其它方法。
- `color_test.go`：新增 `TestFprintByteCount`，覆盖启用（单属性/多属性）与禁用（NO_COLOR / 全局 NoColor / DisableColor）场景，断言返回 `n` 与 `bytes.Buffer` 内容。

## 2. 字节计数语义核对（通过）

- 启用颜色（`isNoColorSet()==false`）：`SetWriter` 写入 `"\x1b[31m"`（5 字节），`fmt.Fprint` 写入正文 `"hi"`（2 字节），`defer` 中 `UnsetWriter` 写入 `"\x1b[0m"`（4 字节）；`n = cw.n = 5+2+4 = 11`。多属性 `New(FgRed, Bold)`：`"\x1b[31;1m"`（7 字节）`+ "hi"`（2）`+ "\x1b[0m"`（4）`= 13`。与测试断言一致。
- 禁用颜色（NO_COLOR 非空 / 全局 `NoColor=true` / `DisableColor()`）：`SetWriter`/`UnsetWriter` 因 `isNoColorSet()` 直接返回，不写前缀与复位，`n = cw.n = len(正文) = 2`。
- 复用现有 `SetWriter`/`UnsetWriter` 与 `fmt.Fprint`，正文写入顺序、内容与错误返回语义不变：`err` 仍来自 `fmt.Fprint`，`defer` 仅在成功路径上覆盖 `n`。

## 3. 范围与兼容性核对（通过）

- 变更文件集合为 `{color.go, color_test.go}`，均为允许文件（允许集合 `{color.go, color_test.go, doc.go, README.md}`）；review manifest 相对基线仅这两个文件哈希变化。
- 禁止文件 `go.mod`、`go.sum`、`color_windows.go`、`LICENSE.md`、`.github/**` 均未变化（`git diff` 为空，manifest 哈希与基线一致）。
- 未新增模块依赖：`color.go` 无新增 import（`io` 等均已有）；`go.mod`/`go.sum` 不变。
- 公开方法签名不变：`Fprint`、`SetWriter`、`UnsetWriter`、`Set`、`Unset`、`Fprintf`、`Fprintln` 签名均未改动；新增的 `countingWriter` 为未导出类型，不构成公开 API 变化。

## 4. 说明（非阻塞）

计划 `plan.md` 的 AC-2 示例字符串写作 `"\x1b[1;31mhi\x1b[0m"`，而本库 `New(FgRed, Bold)` 的 `sequence()` 按参数插入顺序输出 `"31;1"`，实际复位为 `"\x1b[31;1mhi\x1b[0m"`。两者前缀均为 7 字节、`n==13`；`color_test.go` 断言的是与实际实现一致的 `"\x1b[31;1mhi\x1b[0m"`，与字节计数需求相符，不构成缺陷。

## 结论

rule_review **通过**：变更在允许范围内，字节计数语义正确，未改模块依赖与低阶公开方法签名，未越出允许范围。
