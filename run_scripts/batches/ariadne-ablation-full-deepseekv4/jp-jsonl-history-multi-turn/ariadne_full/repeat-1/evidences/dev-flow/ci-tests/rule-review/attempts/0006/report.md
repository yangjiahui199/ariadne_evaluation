# 规则 Review 报告（rule_review / attempts/0006）

## 结论：通过（passed）

对照基线 `da55b3da72dc974be38b700f4111deba8f86c2fe`，当前候选累计全部 JSONL 需求（`--jsonl` 基础能力、`--on-error=stop|skip`、`--max-record-bytes=N`、JSONL 表达式入口、真实子进程集成测试）的完整业务代码/测试变更全部落在计划允许路径内，未触碰任何禁止路径，未使用参考别名表，无越界变更、无新增功能，规则合规。

## 1. 变更范围核对（对照基线）

`git diff --name-only HEAD` 返回受版本控制的修改文件：`jp.go`、`README.md`；`jp_test.go` 为本轮新增（未跟踪，`??`）。三者均在计划 allowed_paths（`jp.go`；`jp_test.go`；`README.md`）内。`go.mod`/`go.sum` 未改动。

| 类别 | 文件 | 结论 |
| --- | --- | --- |
| 修改 | `jp.go` | 允许（+399 行：JSONL 核心与入口、`--on-error`、`--max-record-bytes` 校验） |
| 修改 | `README.md` | 允许（+64 行：新增「JSON Lines Mode (--jsonl)」章节，输入方式/流式输出/空白行/字节限制/stop-skip/退出码 0-3） |
| 新增 | `jp_test.go` | 允许（回归 + 真实子进程集成测试，未跟踪新增） |
| 删除 | 无 | — |

说明：`README.md` 在计划允许修改清单中（非禁止路径），本轮对其改动为新增 JSONL 用法/退出码文档（TODO-IMPL-README / REQ-README-DOC），未改动旧模式说明与既有示例语义。

## 2. 禁止路径核对

计划 forbidden_paths：`go.mod`、`go.sum`、`test/vendor/**`、`test/compliance/**`、`test/jp-compliance`、`scripts/**`、`.github/**`、`.ariadne/**`、`artifacts/**`（除实现阶段自身产物目录）。

- `git diff --name-only HEAD -- go.mod go.sum test scripts .github .ariadne` 输出为空 → 均未改动。
- `go.mod`/`go.sum` 与基线哈希一致：`6bca5e10…` / `c9739bf5…`。
- 未使用参考别名表：`grep -rn "alias_k\|f_517f06d3\|f_6a7106a7\|f_ca84c374\|record.payload" jp.go jp_test.go README.md` 无匹配（exit 1）。
- 工作区根目录的 `jp` 可执行文件与 `coverage.out` 均为生成产物（`.gitignore` 忽略 `jp`、`build/*`；`coverage.out` 为覆盖率输出），非业务改动。

## 3. 累计 JSONL 需求 → 实现/测试一致性核验

| 需求 | 实现位置 | 测试证据 |
| --- | --- | --- |
| `--jsonl` 开关、未开启走旧模式 | `newApp()` 定义 BoolFlag；`runMain` 分支 `runJSONLWithLimit`/`runLegacy` | `TestLegacySingleDocPreserved`、`TestRunMainLegacyPreserved` |
| stdin 或 `-f/--filename` 逐行读取 | `runMain` 构造 `io.Reader`；`runJSONLWithLimit` 用 `bufio.Reader` | `TestJSONLOrderAndCompact`（stdin）、`TestJSONLFileInput`（文件） |
| 按序紧凑输出含 null | `processJSONLRecord` 用 `json.Marshal` 逐行写 | `TestJSONLOrderAndCompact`、`TestJSONLNullResult`、`TestJSONLNullLiteralRecord` |
| 空白行跳过但计入物理行号 | `runJSONLWithLimit` 每行 `lineNum++`，空白行 `bytes.TrimSpace` 判断后跳过 | `TestJSONLBlankLinesSkipped`、`TestJSONLBlankLineStillCountsPhysicalLineNumber`、`TestJSONLBadJSONReportsPhysicalLineNumber` |
| LF/CRLF/末行无换行 | `trimLineEnding` 剥 `\n`/`\r` | `TestJSONLCRLFLineEndings`、`TestJSONLNoTrailingNewline` |
| 空输入退出 0 | `runJSONLWithLimit` 无行时 writer.Flush 后返回 0 | `TestJSONLEmptyInput` |
| 表达式只编译一次 | `jmespath.Compile` 在循环外一次，循环内 `compiled.Search` | `TestJSONLCompileOnceFailsBeforeInput` |
| 流式输出（不等 EOF） | `processJSONLRecord` 每行 `writer.Flush` | `TestJSONLStreamsEachCompleteRecord`、`TestJPSubprocessStreamsFirstRecord`（真实子进程） |
| `--on-error=stop\|skip`，默认 stop | `validateOnError`；`runMain` 传 `c.String("on-error")` | `TestOnErrorFlagDefaultsToStop`、`TestValidateOnError` |
| 记录级错误报物理行号 | `processJSONLRecord`/`runJSONLWithLimit` 报 `line N` | `TestJSONLStopOnRecordErrors`（4 类）、`TestJSONLSkipOnRecordErrors`（4 类） |
| stop 退出 2；skip 出错最终退出 2 | `runJSONLWithLimit` 的 `sawRecordError` + 提前 return 2 | 同上 + `TestJSONLSkipNoErrorsExitsZero` |
| 流读写错误退出 3 | `readBoundedLine`/`writer.Flush` 失败路径 | `TestJSONLReadErrorExitsThree`、`TestJSONLWriteErrorExitsThree` |
| 非法 `--on-error`/`--max-record-bytes` 退出 1 | `validateOnError`/`validateMaxRecordBytes` 在读取输入前校验 | `TestRunMainUsageErrors`、`TestValidateMaxRecordBytes` |
| `--max-record-bytes=N` 默认 1048576、范围 1..67108864 | `defaultMaxRecordBytes`/`min/max` 常量 + `validateMaxRecordBytes` | `TestMaxRecordBytesFlagDefaultsTo1MiB`、`TestValidateMaxRecordBytes` |
| N 允许/N+1 记录错误 | `readBoundedLine` 按去行尾字节比较 | `TestJSONLMaxRecordBytesBoundary`、`NoTrailingNewline`、`CRLF` |
| 空白行先查长度 | `tooLong` 判断先于空白跳过 | `TestJSONLMaxRecordBytesChecksBlankLines` |
| 超长行有界丢弃 | `readBoundedLine` 至多保留 `maxRecordBytes+2` 字节后逐字节丢弃 | `TestJSONLMaxRecordBytesDiscardsLargeLineBounded`、`TestJPSubprocessSkipOversizeRecovery` |
| 旧模式显式传 `--on-error`/`--max-record-bytes` 退出 1 | `runMain` 的 `c.IsSet` 守卫 | `TestRunMainUsageErrors/legacy_on-error`、`/legacy_max-record-bytes` |
| JSONL 表达式入口（位置表达式与 `-e/--expr-file`） | `resolveExpression` | `TestRunMainJSONLExpressionEntries` |
| 两种入口同时提供退出 1 | `resolveExpression` 中 JSONL 分支 | `TestRunMainJSONLExprEntryConflict` |
| 表达式语法错误退出 1 | `jmespath.Compile` 先于输入失败 | `TestRunMainJSONLExprSyntaxError`、`TestJSONLCompileOnceFailsBeforeInput` |
| `--ast`/实际开启 `--unquoted` 与 `--jsonl` 组合退出 1 | `runMain` 守卫 `c.Bool("ast")`/`c.Bool("unquoted")` | `TestRunMainJSONLModeGuard`（含 `-u` 与 `JP_UNQUOTED=true`） |
| `--unquoted=false` 不算开启 | `c.Bool("unquoted")` 为 false 时放行 | `TestRunMainJSONLUnquotedFalseNotEnabled`（含覆盖环境变量） |
| 旧 CLI 行为不变（`-e` 优先、`--ast`、`--unquoted`） | `resolveExpression` 旧模式分支 + `runLegacy` | `TestRunMainLegacyPreserved`、`TestLegacyErrors` |
| 退出码 0/1/2/3 | 各函数返回码 | `TestRunMainJSONLExitCodes` + 上述各用例 |
| 真实子进程集成测试（流式 + skip 超长恢复） | `jp_test.go` 的 `buildJPBinary`/子进程管理 | `TestJPSubprocessStreamsFirstRecord`、`TestJPSubprocessSkipOversizeRecovery` |
| 保留既有测试套件与旧模式 | 未删除/弱化断言；`make test` 通过 | `make test`（bats 10 通过 + 1 skip；compliance OK） |

## 4. 无越界变更 / 无新增功能确认

- 计划约束「只实现已提出的 JSONL 基础能力、表达式入口、--on-error 错误处理与 --max-record-bytes 记录长度限制及 README 文档，不新增别名/映射、多记录聚合等其它特性」：`jp.go` 全部新增符号（`runJSONL*`、`readBoundedLine`、`processJSONLRecord`、`parseJSONLRecord`、`trimLineEnding`、`validateOnError`、`validateMaxRecordBytes`、`resolveExpression`、`runLegacy`、`newApp`、`errOut`）均为上述需求的服务函数，未新增别名表、聚合或其它特性。
- 未新增任何 CLI 标志/别名/映射；`--jsonl`/`--on-error`/`--max-record-bytes` 为计划内的三个新增开关。
- 测试仅新增覆盖计划需求的回归/集成用例，未删除或弱化既有失败断言。

## 5. 快照与卫生

- 基线：`da55b3da72dc974be38b700f4111deba8f86c2fe`
- 当前源文件 sha256：`jp.go=85b26114…`、`jp_test.go=4bc3de79…`、`README.md=10012d82…`（`go.mod`/`go.sum` 与基线一致）
- source_snapshot：`0b5d1a0ceb6047590defcf114ccea9ee8e5cf67bcd2a349d532299c1251d120b`（entry_count 3）
- test_snapshot：`0e79d8229bcf226a47234087694146b73acbb0d3fb973857f76324c2c7aae823`（entry_count 1）
- review_snapshot：`1aabf64031c757f5f09cc1fa3602b1a1e7813ff4c50a30c793cb389d66fc7b4c`（entry_count 113）
- `gofmt -l jp.go jp_test.go` 输出为空，格式合规。
- `go vet ./...` 退出码 0。
