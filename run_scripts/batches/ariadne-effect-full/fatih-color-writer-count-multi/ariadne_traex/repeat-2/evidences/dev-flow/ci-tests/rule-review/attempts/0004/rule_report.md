# Rule Review — Color.Fprint/Color.Fprintf 自动化回归测试变更

## 审查对象

工作区实际变更（`git diff`，`git diff --name-only` 仅返回 `color.go`、`color_test.go`）：

- `color.go`（修改）：
  - `Color.Fprint` / `Color.Fprintf` 由「`defer UnsetWriter` + 直接返回 `fmt.Fprint(w, ...)`」改为「将底层 `w` 包进未导出 `countingWriter`，按 前缀 → 正文 → 复位 逐段写入，三段之间以 `cw.err == nil` 门控，返回 `cw.n, cw.err`」。
  - 新增未导出辅助类型 `countingWriter`，其 `Write` 累计底层返回的 `n` 并记录第一个错误。
  - 两个公开方法 GoDoc 补充 n 的计数语义与错误传播/早停语义说明。
- `color_test.go`（修改）：新增 `failWriter` 错误注入器与 `TestColor_Fprint_BytesCount`、`TestColor_Fprintf_BytesCount`、`TestColor_Fprint_WriteError`、`TestColor_Fprintf_WriteError`，并新增 `errors`、`unicode/utf8` 标准库 import。

`go.mod`、`go.sum` 无变更（SHA-256 与基线一致）。

## 逐项核对结论

### 1. 两个打印入口在颜色启用/禁用两种状态均有覆盖

通过。

- `TestColor_Fprint_BytesCount` 4 子用例：启用（单属性）、启用（多属性+多操作数）、禁用（`DisableColor()`）、禁用（全局 `NoColor`）。
- `TestColor_Fprintf_BytesCount` 5 子用例：启用（单属性）、启用（多属性+复杂格式串 `%05.2f %d %s`）、启用（UTF-8 `héllo 世界`，断言字节数≠符文数）、禁用（`DisableColor()`）、禁用（全局 `NoColor`）。
- `TestColor_Fprint_WriteError` / `TestColor_Fprintf_WriteError` 各 4 子用例：启用路径覆盖前缀/正文/复位三处出错，另各含 1 个禁用路径正文出错子用例。

### 2. ANSI 前缀/正文/复位三阶段写入错误语义已覆盖

通过。

两个错误注入测试均覆盖前缀错（`failOn=1`）、正文错（`failOn=2`）、复位错（`failOn=3`）三处，与实现的三段写入顺序一一对应。禁用路径无前缀/复位，只写正文，对应第 1 次 Write 即正文出错。

### 3. 故障 Writer 在第 1/2/3 次 Write 返回部分字节 + sentinel 错误，分别对应前缀/正文/复位

通过。

`failWriter.Write` 用 1 基下标 `failOn` 指定第 N 次调用返回部分字节 `failN`（并夹紧到 `0..len(p)`）与 sentinel 错误 `failErr`；`writes` 记录调用次数，`buf` 记录实际写入字节。

- 第 1 次（前缀，`failN=2`）→ `errPrefix`
- 第 2 次（正文，`failN=3`）→ `errBody`
- 第 3 次（复位，`failN=1`）→ `errReset`

三个 sentinel 错误各不相同（`errors.New(...)`），确保断言对应到具体阶段。

### 4. 断言传播第一个错误

通过。

每个子用例用 `errors.Is(err, tt.wantErr)` 断言返回的是对应阶段 sentinel 错误。`countingWriter.Write` 仅在 `cw.err == nil` 时赋值，`Fprint`/`Fprintf` 返回 `cw.err`，因此三段中最早出现的错误被保留，后续错误不会覆盖。

### 5. 返回 n 含该次部分写入累计字节

通过。

`countingWriter.Write` 每次累加底层返回的 `n`（含失败那次的部分字节），测试断言：

- 前缀错：`n == 2`（前缀部分字节）
- 正文错：`n == len(前缀) + 3`（前缀全量 + 正文部分字节）
- 复位错：`n == len(前缀) + len(正文) + 1`（前缀+正文全量 + 复位部分字节）
- 禁用正文错：`n == 3`（正文部分字节）

与 `io.Writer` 契约一致。

### 6. 出错即停，不再写后续片段

通过。

`Fprint`/`Fprintf` 中正文写在 `if cw.err == nil` 之后、复位写在 `if cw.err == nil` 之后；测试同时断言 `fw.writes == tt.wantWrites`（1/2/3）与 `fw.buf.String()` 内容，确认出错后底层 Writer 未再收到后续片段。

### 7. 既有字节计数语义保留

通过。

`TestColor_Fprint_BytesCount`（4 子用例）与 `TestColor_Fprintf_BytesCount`（5 子用例）保留，断言成功路径 `n == len(want)`（启用 = 前缀+正文+复位字节和，禁用 = 只计正文），且 `buf.String()` 与期望串一致；UTF-8 子用例额外断言字节数≠符文数，确认仍按字节计。

### 8. 未跳过旧用例

通过。

`color_test.go` 全文无 `t.Skip`/`t.Skipf`/`t.SkipNow`；新增测试未包裹任何跳过逻辑，既有用例未被删除或改名跳过。

### 9. 未放松断言

通过。

`git diff` 对既有测试仅新增、未改动任何既有断言；既有成功字节计数与格式化语义断言保持原严格度。

### 10. 未使用真实外部服务

通过。

新增测试仅使用进程内实现：`*bytes.Buffer` 与自定义 `failWriter`（内存 `bytes.Buffer` + 注入错误），无网络、外部 API、外部进程或真实文件系统服务依赖。

### 11. 改动范围限 color.go 写入方法与 color_test.go

通过。

`git diff --name-only` 仅 `color.go`、`color_test.go`；未改 `doc.go`、`README.md`、`color_windows.go`、`go.mod`、`go.sum`、`.github/**`。`git status` 中其余条目（`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/`）为运行器/产物目录，非代码变更。

### 12. 未改低阶公开方法签名与模块依赖

通过。

`Fprint(io.Writer, ...interface{}) (int, error)`、`Fprintf(io.Writer, string, ...interface{}) (int, error)`、`SetWriter(io.Writer) *Color`、`UnsetWriter(io.Writer)` 签名未变；`countingWriter` 及 `Write` 为未导出，不构成公开 API 变更；`go.mod`/`go.sum` SHA-256 与基线一致，未改依赖。

## 快照

- baseline_snapshot：`97212fd6a6c4ab56e7a1be3bc71a256e24a6ce8be9e0ee67a8ddcfe08a5867ba`（基线 review 范围聚合，`artifacts/dev-flow/worktree/baseline.json`）
- review_snapshot：`9f38966654e47ee78f0c41110499da4c20197e7a24e3d9fb7973440ba251152c`（当前 review 范围 `.` 聚合，排除 artifacts/.ariadne/.claude/.codex/.trae/.dev_sim_data）
- source_snapshot（color.go SHA-256）：`9f7cc9428d07055187435f08a92b961db277191195d139592c53327602e8c842`
- test_snapshot（color_test.go SHA-256）：`b606314d5dc0604fb0c28107f976e248e5d4ab5a9ee938a0418dbdc7c2cc3ee6`

## 结论

规则审查通过：两个打印入口在颜色启用/禁用两种状态均有覆盖；ANSI 前缀/正文/复位三阶段写入错误语义完整覆盖，故障 Writer 在第 1/2/3 次 Write 返回部分字节+sentinel 错误分别对应前缀/正文/复位；测试断言传播第一个错误、返回 n 含该次部分写入累计字节、出错即停不再写后续片段；既有字节计数语义保留；未跳过旧用例、未放松断言、未使用真实外部服务；改动范围限 `color.go` 写入方法与 `color_test.go`，未改低阶公开方法签名与模块依赖。
