# rule_review 报告（attempt 0005）

## 范围与快照

- worktree_root：`.`
- review scope：`paths=["."]`，`exclude=["artifacts","jp","build",".dev_sim_data","coverage.out"]`
- baseline_snapshot：`60dd2ef97b08924538b434092ce1528e7e3cd377498427376c5d17c96690c2f5`（110 entries，来自 `artifacts/dev-flow/worktree/baseline.json`）
- review_snapshot：`dd86ec8c9bd170f613a667d429988e492493b9a519c0fa9046fb6afdd1bde901`（112 entries，`dev_sim snapshot . --manifest` 实测）
- source_snapshot：`dadd57e148f76ce6e5e0258256eac5dcc8115dd78543fdda32545f40749014f0`（`dev_sim snapshot jp.go go.mod go.sum Makefile` 实测，4 entries）
- test_snapshot：`5962cb0f5da8d9517d50c5f3c4f606f9454f1040d86f8d9d6883ba9124e4d744`（`dev_sim snapshot jp_test.go test/cases` 实测，3 entries）

> 说明：本轮（第 6 轮）实现节点已落地 `--jsonl` 表达式入口与组合限制（见 `artifacts/dev-flow/implementations/implementation.json`，source_snapshot=`dadd57e1…`）。本轮对当前源码重新实测三组快照，均与 `artifacts/dev-flow/implementations/source.json` 记录一致（source=`dadd57e1…`、test=`5962cb0f…`、review=`dd86ec8c…`）。source_snapshot 与第 5 轮不同（`jp.go` 本轮新增 `--jsonl` 用法校验分支）；test_snapshot 因 `jp_test.go` 新增表达式入口用例而更新；review_snapshot 因 `jp.go`、`README.md`、`jp_test.go`、`test/cases/jsonl.bats` 变化而更新。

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

禁止路径中无任何文件出现在 added/removed/modified 集合内。

## 第 6 轮需求专项核对（--jsonl 表达式入口与组合限制）

按本轮任务对 `jp.go`、`jp_test.go`、`test/cases/jsonl.bats`、`README.md` 逐项 review：

1. **位置表达式与 -e/--expr-file 分别可用**：`runMain` 中表达式读取路径复用既有逻辑（`jp.go:105-117`）——`--expr-file` 非空时从文件读取，否则取 `c.Args()[0]`。`--jsonl` 下二者各自独立提供表达式：`TestJSONLSubprocessExprFile` 分别用 `-e` 与 `--expr-file` 断言结果与位置参数等价；`test/cases/jsonl.bats` 的 `-e`/`--expr-file` 用例同样覆盖。符合。

2. **同时提供两种入口报用法错误退出 1**：`jp.go:101-103` 在 `--jsonl` 分支内（读表达式文件与读输入之前）判断 `c.String("expr-file") != "" && len(c.Args()) > 0` 即 `errMsg` 返回 1。`TestJSONLSubprocessExprEntryConflict` 以坏 JSON 输入验证退出 1（若已读输入并当作记录处理则退出 2），证明冲突在读输入前被捕获；bats `--jsonl rejects both --expr-file and a positional expression` 亦覆盖。符合。

3. **表达式语法错误报用法错误退出 1（读输入前）**：`runJSONLStreams`（`jp.go:249-257`）在循环外 `jmespath.Compile` 失败即返回 1，先于 `processJSONL` 读取输入；既有 `TestJSONLInvalidExpressionFailsBeforeReadingInput` 用 `failIfRead` 确认未读输入，本轮 `TestJSONLSubprocessExprSyntaxError` 与 bats `--jsonl invalid expression exits 1 with non-empty stderr` 进一步覆盖。符合。

4. **--ast 与 --jsonl 组合报用法错误退出 1**：`jp.go:95-97` 在 `--jsonl` 分支内判断 `c.Bool("ast")` 即 `errMsg` 返回 1，先于旧模式的 AST 打印分支（`jp.go:118-132`）；`TestJSONLSubprocessAstIncompat` 断言退出 1 且 stdout 无 AST，bats `--jsonl rejects --ast` 覆盖。符合。

5. **实际开启的 --unquoted 与 --jsonl 组合退出 1；--unquoted=false 不算开启**：`jp.go:98-100` 用 `c.Bool("unquoted")` 判断（而非 `c.IsSet`），故 `--unquoted`/`--unquoted=true`/`JP_UNQUOTED` 为真时返回 1，显式 `--unquoted=false` 时 `c.Bool("unquoted")` 为 false、不触发。`TestJSONLSubprocessUnquotedIncompat`（`--unquoted`/`--unquoted=true` 退出 1）与 `TestJSONLSubprocessUnquotedFalseAllowed`（`--unquoted=false` 退出 0 且输出紧凑 JSON `"bar"`）分别覆盖；bats 对应用例亦覆盖。符合。

6. **旧单文档模式行为不变**：本轮新增的所有 `--jsonl` 用法校验均位于 `if c.Bool("jsonl")` 分支内，旧模式（`runSingle`/`writeResult`/`--ast`/`-c`/`-u`/`-e` 及退出码 1/2/3）路径不变；旧模式对 `--on-error`/`--max-record-bytes` 的显式拒绝（`jp.go:87-89`）保留。旧模式下 `--expr-file` 与位置参数并存时沿用既有「静默使用 expr-file」行为，未因本轮 `--jsonl` 互斥校验而改变（该互斥校验仅在 `--jsonl` 分支生效）。符合。

7. **README 补充输入方式/流式输出/空白行/字节长度限制/stop/skip 策略/退出码约定**：`README.md:108-159` 新增「JSON Lines Mode (--jsonl)」小节，逐项说明 Input、Expression entry（位置参数与 `-e/--expr-file` 二选一）、Streaming output、Blank lines、Byte length limit（`--max-record-bytes=N` 默认 1048576、范围 1..67108864、不含 LF/CRLF）、Stop/skip policy（`--on-error=stop|skip`）、Exit codes（0=成功、1=用法或表达式错误、2=记录错误、3=流读写错误）及 Incompatibilities（`--jsonl` 与 `--ast`/实际开启的 `--unquoted` 不兼容、`--unquoted=false` 允许、`--on-error`/`--max-record-bytes` 仅限 `--jsonl`）。与实现行为一致。符合。

8. **补齐对应测试且回归基线保留**：`jp_test.go` 本轮新增 6 个测试函数（`TestJSONLSubprocessExprFile`、`TestJSONLSubprocessExprEntryConflict`、`TestJSONLSubprocessExprSyntaxError`、`TestJSONLSubprocessAstIncompat`、`TestJSONLSubprocessUnquotedIncompat`、`TestJSONLSubprocessUnquotedFalseAllowed`）；`test/cases/jsonl.bats` 本轮新增表达式入口与组合限制用例（`-e`、`--expr-file`、两种入口并存、语法错误、`--ast`、`--unquoted`、`--unquoted=false`）。`go test -list '^Test'` 实测 42 个测试函数：第 2/3/4/5 轮既有 36 个用例（含 `TestJSONLLineReader*`、`TestProcessJSONL*`、`TestJSONLStreams*`、`TestParseMaxRecordBytes`、`TestJSONLSubprocessStreamsFirstRecordBeforeEOF`、`TestJSONLSubprocessSkipOverlongRecovery`）逐一保留，未删除、未放宽任何既有断言。符合。

## 结论

真实代码/测试/文档差异全部落在允许路径，无违规文件；第 6 轮 `--jsonl` 表达式入口（位置表达式与 `-e/--expr-file` 分别可用、两种入口互斥、语法错误读输入前退出 1、`--ast` 与实际开启的 `--unquoted` 组合退出 1、`--unquoted=false` 不算开启、旧模式不变、README 文档、测试补齐）逐项符合要求，第 2-5 轮有效需求作为回归基线全部保留。rule_review **passed**。
