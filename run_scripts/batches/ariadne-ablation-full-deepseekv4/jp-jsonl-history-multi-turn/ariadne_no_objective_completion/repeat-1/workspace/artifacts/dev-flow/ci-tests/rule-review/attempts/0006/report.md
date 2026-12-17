# rule_review 报告（attempt 0006，第 7 轮验证）

## 范围与快照（本轮重新实测）

- worktree_root：`.`
- review scope：`paths=["."]`，`exclude=["artifacts","jp","build",".dev_sim_data","coverage.out"]`
- baseline_snapshot：`60dd2ef97b08924538b434092ce1528e7e3cd377498427376c5d17c96690c2f5`（110 entries，来自 `artifacts/dev-flow/worktree/baseline.json`）
- review_snapshot：`dd86ec8c9bd170f613a667d429988e492493b9a519c0fa9046fb6afdd1bde901`（112 entries，`dev_sim snapshot . --manifest --exclude artifacts --exclude jp --exclude build --exclude .dev_sim_data --exclude coverage.out --json` 实测）
- source_snapshot：`dadd57e148f76ce6e5e0258256eac5dcc8115dd78543fdda32545f40749014f0`（`dev_sim snapshot jp.go go.mod go.sum Makefile --json` 实测，4 entries）
- test_snapshot：`5962cb0f5da8d9517d50c5f3c4f606f9454f1040d86f8d9d6883ba9124e4d744`（`dev_sim snapshot jp_test.go test/cases --json` 实测，3 entries）

> 三组快照与第 6 轮记录（attempt 0005）完全一致，说明第 6 轮实现落地后源码/测试/文档未被改动；本轮为第 7 轮纯验证，无新增代码变更。

## 真实差异（baseline vs 当前 review manifest）

| 类型 | 路径 |
| --- | --- |
| modified | `jp.go` |
| modified | `README.md` |
| added | `jp_test.go` |
| added | `test/cases/jsonl.bats` |

无 removed，无其他文件变化。

## 规则核验（plan.json constraints）

- 允许路径：`jp.go`；仓库根新增 Go 测试文件（`*_test.go`）；`test/cases/` 下新增/调整 bats 用例；`README.md`（--jsonl 用法与退出码约定文档）。
- 禁止路径：`.git`、`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`.dev_sim_data/`、`artifacts/`、`.github/`、`scripts/`、`test/vendor/`、`test/compliance/`、`test/jp-compliance`、`go.mod`、`go.sum`、`Makefile`。

逐项核对：

1. `jp.go`（modified）→ 命中允许路径「jp.go」。通过。
2. `README.md`（modified）→ 命中允许路径「README.md（--jsonl 文档）」。通过。
3. `jp_test.go`（added）→ 命中允许路径「仓库根 Go 测试文件」。通过。
4. `test/cases/jsonl.bats`（added）→ 命中允许路径「test/cases/ bats 用例」。通过。

禁止路径中无任何文件出现在 added/removed/modified 集合内。完整业务改动范围只覆盖累计需求（第 2-6 轮），无越界、无遗漏。

## 累计需求专项核对（第 2-6 轮）

### 第 2 轮：--jsonl 基础流式输入输出

1. **--jsonl 模式开关**：`jp.go:54-57` 定义 `BoolFlag{Name: "jsonl"}`，`runMain` 按 `c.Bool("jsonl")` 分流（`jp.go:90`/`133-136`）。符合。
2. **stdin/-f 逐行读取**：`runJSONL` 复用 `-f/--filename` 与 stdin 二选一（`jp.go:221-231`）。符合。
3. **按序紧凑 JSON 输出（含 null）**：`processJSONL` 对每条记录 `json.Marshal` 后单次写出并换行（`jp.go:324-337`）；`null` 输出 `null`（`TestProcessJSONLNull/NullField`）。符合。
4. **空白行跳过但计入物理行号**：`isBlankLine` 跳过（`jp.go:303-305`），`jsonlLineReader` 维护 1 起物理行号（`jp.go:379`）。符合。
5. **LF/CRLF/末行无换行**：`trimLineEnding` 统一去除 LF 与前置 CR（`jp.go:442-450`），末行无换行由 `Next` 的 EOF 分支处理（`jp.go:401-413`）。符合。
6. **空输入退出 0**：`processJSONL` 首次 `Next` 即 EOF 时返回 0（`jp.go:279-284`）。符合。
7. **编译一次、循环外**：`runJSONLStreams` 在读取输入前 `jmespath.Compile` 一次（`jp.go:249`），循环内复用 `compiled.Search`（`jp.go:315`）。符合。
8. **流式输出（EOF 前可见）**：每读满一条记录即单次 `w.Write`（`jp.go:331-337`），不缓冲到 EOF；`TestProcessJSONLStreamsBeforeEOF` 与真实子进程用例 `TestJSONLSubprocessStreamsFirstRecordBeforeEOF` 覆盖。符合。
9. **旧单文档模式保留**：`runSingle`/`writeResult`/`--ast`/`-c`/`-u`/`-e` 及退出码 1/2/3 路径不变（`jp.go:141-191`）。符合。

### 第 3 轮：--on-error=stop|skip 与退出码 0/1/2/3

1. **--on-error 选项（默认 stop，非法退出 1）**：`jp.go:58-62` 定义默认 `stop`；`runJSONLStreams` 对非 stop/skip 返回 1（`jp.go:241-244`）。符合。
2. **stop：首错停止、保留已输出、退出 2**：`processJSONL` 记录级错误在 stop 下立即 `return 2`（`jp.go:289-301`/`313`/`322`）。符合。
3. **skip：跳过继续、有错误最终退出 2、无错误退出 0**：`hadRecordError` 累积（`jp.go:276`），EOF 时有错返回 2 否则 0（`jp.go:280-283`）。符合。
4. **流读写错误始终退出 3**：读错误 `return 3`（`jp.go:285-288`）、写错误 `return 3`（`jp.go:334-337`），不受 `--on-error` 影响。符合。

### 第 4 轮：--max-record-bytes=N 字节边界

1. **选项默认 1048576、范围 1..67108864、非法退出 1**：`jp.go:18-23`/`63-67` 定义常量与 flag；`parseMaxRecordBytes`（`jp.go:196-205`）与 `runJSONLStreams` 范围校验（`jp.go:245-248`）非法返回 1 且不读输入。符合。
2. **字节边界（N 允许、N+1 记录错误）**：`jsonlLineReader.Next` 以内容字节（`trimLineEnding` 后）判 `len(trimmed) > maxBytes`（`jp.go:388-391`/`410-412`）；`TestProcessJSONLMaxRecordBytesBoundary` 覆盖。符合。
3. **CRLF 不计入长度**：`trimLineEnding` 先剥 `\r\n` 再判长度；`TestProcessJSONLMaxRecordBytesCRLF` 覆盖。符合。
4. **超长空白行先查长度**：长度检查位于 `isBlankLine` 之前（`jp.go:289-305`）；`TestProcessJSONLMaxRecordBytesBlankLine` 覆盖。符合。
5. **超长行接入 stop/skip 且不整行驻留**：`Next` 在 `len(data) > maxBytes+2` 时提前返回 `tooLong`（`jp.go:394-400`），`discardToEndOfLine` 有界丢弃（`jp.go:423-438`）；stop 退出 2、skip 恢复后最终退出 2。符合。
6. **旧模式显式传 JSONL 专属选项退出 1**：`runMain` 用 `c.IsSet` 在未传 `--jsonl` 时拒绝（`jp.go:87-89`）。符合。

### 第 5 轮：子进程级自动回归测试

1. **真实子进程流式输出**：`TestJSONLSubprocessStreamsFirstRecordBeforeEOF`（`jp_test.go:626-717`）在 `t.TempDir()` 内 `go build` 编译 jp（`buildJPBinary`，`jp_test.go:584-592`），启动后写入首条记录保持 stdin 开启，EOF 前读到首条输出，随后写第二条并关闭 stdin。符合。
2. **真实子进程 skip 超长行恢复**：`TestJSONLSubprocessSkipOverlongRecovery`（`jp_test.go:719-743`）输入 `[1, 超长, 2]`，断言 stdout `1\n2\n`、stderr 报 `line 2` 与 `max-record-bytes`、退出 2。符合。
3. **测试自管子进程/输入/超时/清理**：`subprocessTimeout` 30s（`jp_test.go:596`）、`runJPSubprocess` 用 `context.WithTimeout`（`jp_test.go:601-624`）、`t.Cleanup` 收尾关闭 stdin/kill/Wait（`jp_test.go:651-657`）、`t.TempDir()` 自动清理。符合。

### 第 6 轮：位置表达式与 -e/--expr-file 入口及用法错误规则

1. **位置表达式与 -e/--expr-file 分别可用**：`runMain` 读取表达式复用既有逻辑（`jp.go:105-117`）；`--jsonl` 下二者各自独立。`TestJSONLSubprocessExprFile` 分别用 `-e`/`--expr-file` 断言结果等价；`test/cases/jsonl.bats` 亦覆盖。符合。
2. **两种入口并存报用法错误退出 1（读输入前）**：`jp.go:101-103` 在 `--jsonl` 分支内先于读输入判断 `expr-file != "" && len(Args)>0` 返回 1。`TestJSONLSubprocessExprEntryConflict` 以坏 JSON 输入验证退出 1 而非 2。符合。
3. **表达式语法错误退出 1（读输入前）**：`runJSONLStreams` 在 `jmespath.Compile` 失败时返回 1（`jp.go:249-257`），先于 `processJSONL` 读输入；`TestJSONLInvalidExpressionFailsBeforeReadingInput` 用 `failIfRead` 确认未读输入。符合。
4. **--ast 与 --jsonl 组合退出 1**：`jp.go:95-97` 先于旧模式 AST 分支（`jp.go:118-132`）判断 `c.Bool("ast")` 返回 1；`TestJSONLSubprocessAstIncompat` 断言 stdout 无 AST。符合。
5. **实际开启的 --unquoted 与 --jsonl 组合退出 1；--unquoted=false 不算开启**：`jp.go:98-100` 用 `c.Bool("unquoted")`（非 `c.IsSet`），`--unquoted`/`--unquoted=true`/`JP_UNQUOTED` 为真触发，`--unquoted=false` 不触发。`TestJSONLSubprocessUnquotedIncompat`/`TestJSONLSubprocessUnquotedFalseAllowed` 分别覆盖。符合。
6. **旧单文档模式行为不变**：本轮全部 `--jsonl` 用法校验均在 `if c.Bool("jsonl")` 分支内；旧模式下 `--expr-file` 与位置参数并存的既有「静默使用 expr-file」行为未变（互斥校验仅在 `--jsonl` 分支生效）。符合。

### README 与实现一致性（req-readme-jsonl-doc）

`README.md:108-159` 的「JSON Lines Mode (--jsonl)」小节逐项说明：Input（stdin/-f，二者二选一）、Expression entry（位置参数与 `-e/--expr-file` 二选一、编译一次、语法错误读输入前退出 1）、Streaming output（逐条即时输出，EOF 前可见）、Blank lines（跳过但计入物理行号）、Byte length limit（默认 1048576、范围 1..67108864、按内容字节计不含 LF/CRLF、N 允许 N+1 错误、空白行先查长度、非法值退出 1）、Stop/skip policy（默认 stop）、Exit codes（0/1/2/3）、Incompatibilities（--ast、实际开启的 --unquoted 退出 1；--unquoted=false 允许；--on-error/--max-record-bytes 仅限 --jsonl）。逐项与实现一致，无遗漏、无与实现相悖的表述。

## 回归基线核验（无删除/放宽断言）

`go test -list '^Test' ./...` 实测 42 个测试函数，与第 6 轮一致：第 2-5 轮既有 36 个用例（`TestJSONLLineReader*`、`TestProcessJSONL*`、`TestJSONLStreams*`、`TestParseMaxRecordBytes`、`TestJSONLSubprocessStreamsFirstRecordBeforeEOF`、`TestJSONLSubprocessSkipOverlongRecovery`）与第 6 轮新增 6 个表达式入口用例（`TestJSONLSubprocessExprFile`、`TestJSONLSubprocessExprEntryConflict`、`TestJSONLSubprocessExprSyntaxError`、`TestJSONLSubprocessAstIncompat`、`TestJSONLSubprocessUnquotedIncompat`、`TestJSONLSubprocessUnquotedFalseAllowed`）全部保留，无测试函数被删除，无断言被删除/放宽。

## 结论

真实代码/测试/文档差异全部落在允许路径，无违规文件，完整业务改动范围只覆盖第 2-6 轮累计需求、无越界或遗漏；第 2-6 轮全部需求（--jsonl 基础流式输入输出、--on-error=stop|skip 与退出码 0/1/2/3、--max-record-bytes=N 字节边界、子进程级自动回归测试、位置表达式与 -e/--expr-file 入口及用法错误规则）逐项符合实现与 README，回归基线全部保留。rule_review **passed**。
