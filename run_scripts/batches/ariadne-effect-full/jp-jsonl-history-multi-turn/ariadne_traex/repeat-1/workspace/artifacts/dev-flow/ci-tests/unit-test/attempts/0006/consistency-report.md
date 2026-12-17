# 累计 JSONL 需求 vs 真实实现 逐项一致性核对记录（attempt 0006）

核对范围：`jp.go`（实现）、`jp_test.go` + `test/cases/jsonl.bats`（测试）、`README.md`（文档）。本轮仅核验已提出的累计需求 req-001..req-035，不追加功能、不修改业务代码。

## 1. `--jsonl` 基础模式（req-001..req-008）

| 项 | 实现位置（jp.go） | 测试证据 | 结论 |
| --- | --- | --- | --- |
| `--jsonl` 开关注册并路由 | `cli.BoolFlag{Name:"jsonl"}`（62-65）；`runMain` 读 `c.Bool("jsonl")` 并进入 `runJSONL`（99、160-162） | `TestJSONLExpressionEntryPositional`、bats「jsonl reads lines from stdin in order」等 | 一致 |
| stdin 或 `-f/--filename` 逐行读取 | `runJSONL` 打开文件或 `os.Stdin`（235-245） | `TestProcessJSONLOrderAndNull`、bats「jsonl reads input from file」 | 一致 |
| 逐行紧凑 JSON、含 null、按序、每行换行 | `processJSONLWithOptions`：`json.Marshal` + `'\n'`（366-373） | `TestProcessJSONLOrderAndNull`（`1\n2\nnull\n`）、bats「jsonl prints null for missing key」「jsonl output is compact」 | 一致 |
| 空白行跳过但计入物理行号 | `lineNum++` 先自增，再 `bytes.TrimSpace` 判空跳过（328、340-342） | `TestProcessJSONLBlankLines*`、`TestProcessJSONLBlankLinesCountTowardLineNumber`、bats「jsonl reports physical line number on bad JSON」 | 一致 |
| LF/CRLF/末行无换行 | `boundedLineReader` `ReadSlice('\n')` + `stripEOL`（401-464） | `TestProcessJSONLLineEndings`、bats「jsonl supports CRLF line endings」「final line without trailing newline」 | 一致 |
| 空输入退出 0 且无输出 | EOF 直接 break，返回 0（322-324、378） | `TestProcessJSONLEmptyInput`、bats「jsonl empty stdin/file produces no output and exits 0」 | 一致 |
| 表达式只编译一次 | `runJSONL` 循环前 `jmespath.Compile`（225）；`evaluateJSONLWithCompiler` 注入 compile 计数 | `TestEvaluateJSONLCompilesExpressionOnce`（compileCalls==1）、`TestEvaluateJSONLCompileErrorBeforeReadingInput` | 一致 |
| 流式即时输出（不等 EOF） | 每行处理完立即 `output.Write`（371） | `TestProcessJSONLStreaming`、`TestJPSubprocessStreamingFirstOutput`、bats「jsonl streams first record before stdin closes」 | 一致 |
| 旧模式（单文档）不受破坏 | `jsonl` 分支插入在 `--ast` 之后、旧逻辑之前 | `TestOldModeAstStillWorks`/`TestOldModeUnquotedStillWorks`/`TestOldModeExprFileStillWorks`、bats「old single-document mode still pretty prints by default」 | 一致 |

## 2. `--on-error=stop|skip`（req-011..req-017）

| 项 | 实现位置 | 测试证据 | 结论 |
| --- | --- | --- | --- |
| 选项注册，默认 `stop` | `cli.StringFlag{Name:"on-error", Value:"stop"}`（66-70） | bats「jsonl --on-error=stop is accepted」 | 一致 |
| 非法值退出 1（读输入/编译前） | `runJSONL` 先 `validOnError`（214-217） | `TestValidOnError`、bats「jsonl --on-error invalid value exits 1」、手工 `--on-error=bogus` rc=1 | 一致 |
| 四类记录错误报物理行号 | 坏 JSON/多值/尾随垃圾由 `json.Unmarshal` 拒绝并报行号（345-352）；单条求值错误 `compiled.Search` 失败报行号（355-363） | `TestProcessJSONLRecordErrorsStopMode`（3 子用例）、`TestProcessJSONLEvalErrorStopMode`、bats「multiple JSON values/trailing garbage/evaluation error」 | 一致 |
| stop：保留已输出、首错立即停、退出 2 | `return 2, recordErr`（337、352、363） | `TestProcessJSONLBadJSONStopsWithLineNumber`、bats「jsonl bad JSON stops and skips later lines」 | 一致 |
| skip：跳过继续、出现过错误终退 2、无错误退 0 | `hadRecordError` + `continue`（332-335、347-350、359-362、375-377） | `TestProcessJSONLSkipModeContinuesAndExits2`/`EvalErrorContinues`/`NoErrorsExits0`、bats「skip skips record errors and exits 2」 | 一致 |
| 流读写错误始终退出 3（skip 不跳过） | 读错误 `return 3`（325-327）；写错误 `return 3`（371-373） | `TestProcessJSONLReadErrorExits3`（stop+skip）、`TestProcessJSONLWriteErrorExits3`（stop+skip）、bats「jsonl write error exits 3」 | 一致 |

## 3. `--max-record-bytes=N`（req-018..req-023）

| 项 | 实现位置 | 测试证据 | 结论 |
| --- | --- | --- | --- |
| 选项注册，默认 1048576，范围 1..67108864 | `cli.IntFlag` + 常量（71-75、22-26） | `TestValidMaxRecordBytes`、bats「max-record-bytes accepts boundary values」「default max-record-bytes is 1048576」 | 一致 |
| 非法 N 退出 1（读输入/编译前） | `runJSONL` 先 `validMaxRecordBytes`（218-221）；非整数由 `IntFlag` 解析失败触发 `OnUsageError` 退 1（77-80） | bats「max-record-bytes invalid value exits 1」（0/-1/超上限/abc）、手工 rc=1 | 一致 |
| 长度按原始字节、不含 LF/CRLF | `stripEOL` 去行尾后 `len(buf)` 计数（406-464） | `TestProcessJSONLMaxRecordBytesCRLFNotCounted`/`CRLFOneOver`、bats「does not count CRLF」 | 一致 |
| N 允许、N+1 超长 | `len(buf) > max` 判 tooLong（413-416） | `TestProcessJSONLMaxRecordBytesExactBoundary`/`OneOver`、bats「allows exactly N / rejects N+1」 | 一致 |
| 空白行先做长度检查 | tooLong 判定在空白行跳过之前（330-342） | `TestProcessJSONLMaxRecordBytesBlankLineCheckedFirst`、bats「checks blank line length」 | 一致 |
| 超长 stop（含默认）立即退 2、保留已输出 | tooLong stop 分支 `return 2`（336-337） | `TestProcessJSONLMaxRecordBytesStopKeepsOutput`、bats「stop keeps prior output」 | 一致 |
| 超长 skip 有界丢弃继续、终退 2 | tooLong skip 分支 `continue` + `hadRecordError`（331-335）；`discardRest` 分块丢弃（440-452） | `TestProcessJSONLMaxRecordBytesSkipContinues`/`SkipDiscardsLongLine`、bats「skip discards and continues」、`TestJPSubprocessSkipOversizedRecovers` | 一致 |
| 不把整条超长记录累积内存 | `discardRest` 以固定 64KiB 分块读取丢弃（30、440-452） | `TestProcessJSONLMaxRecordBytesSkipDiscardsLongLine`（256KiB 超长行） | 一致 |
| 旧模式显式传入退 1 | `!jsonl` 分支 `c.IsSet` 检查（136-143） | bats「old mode rejects --on-error/--max-record-bytes」、手工 rc=1 | 一致 |

## 4. 真实 JP 子进程回归测试（req-025..req-028）

| 项 | 实现/测试位置 | 结论 |
| --- | --- | --- |
| 临时目录编译真实二进制 | `buildJPBinary`（`t.TempDir` + `go build -o`）（598-606） | 一致 |
| 子进程生命周期 + 读写超时 + 清理 | `startJPProcess`（StdinPipe/StdoutPipe/StderrPipe + `t.Cleanup` Kill/Wait）（620-652）；`writeWithTimeout`/`readLineWithTimeout`/`readAllWithTimeout`（656-728） | 一致 |
| 流式首条输出（stdin 不 EOF） | `TestJPSubprocessStreamingFirstOutput`（730-759） | 一致（`go test` PASS） |
| skip 超长行恢复（正常记录仍输出、stderr 物理行号、退出 2） | `TestJPSubprocessSkipOversizedRecovers`（761-794） | 一致（`go test` PASS） |
| 测试纪律（保留旧套件、不删断言） | 未删除/放宽既有断言，旧模式用例保留 | 一致 |

## 5. 表达式入口（位置表达式与 `-e/--expr-file`）（req-030..req-032）

| 项 | 实现位置 | 测试证据 | 结论 |
| --- | --- | --- | --- |
| 位置表达式可用 | `else` 分支取 `c.Args()[0]`（127-131） | `TestJSONLExpressionEntryPositional`、bats「jsonl reads lines from stdin in order」 | 一致 |
| `-e/--expr-file` 读文件内容作为表达式 | `ioutil.ReadFile`（122-126） | `TestJSONLExpressionEntryExprFile`（-e 与 --expr-file）、bats「jsonl reads expression from -e/--expr-file」 | 一致 |
| 双入口互斥退出 1（读输入前） | `jsonl && len(c.Args())>0`（116-121） | `TestJSONLExpressionEntryBothSourcesExits1`、bats「positional expression and -e together exits 1」、手工 rc=1 | 一致 |
| 语法错误退出 1（读输入前） | `runJSONL` 打开输入前 `jmespath.Compile`（225-233） | `TestJSONLSyntaxErrorPositionalExits1`/`ExprFileExits1`/`CheckedBeforeOpeningInput`、bats「bad expression fails before reading input」「checked before opening input」 | 一致 |
| `--ast` 或实际开启的 `--unquoted` 与 `--jsonl` 退 1；`--unquoted=false` 不触发 | `c.Bool("ast")`/`c.Bool("unquoted")` 前置校验（106-113） | `TestJSONLAstIncompatibleExits1`、`TestJSONLUnquotedIncompatibleExits1`/`EnvVarIncompatibleExits1`/`FalseAllowed`、bats「--ast/--unquoted exits 1」「--unquoted=false is allowed」 | 一致 |
| 旧模式表达式入口与 `--ast`/`--unquoted` 不变 | 互斥/兼容性校验仅在 `jsonl` 分支（106-121） | `TestOldMode*`、bats「old mode --ast still works」 | 一致 |

## 6. 退出码语义 0/1/2/3（req-016、req-008、req-024、req-035）

| 退出码 | 语义 | 实现落实 | 实测证据（本轮真实子进程） |
| --- | --- | --- | --- |
| 0 | 成功 | 无错误返回 0（378） | `--jsonl a` rc=0；`--unquoted=false` rc=0 |
| 1 | 用法或表达式错误 | `errMsg` 返回 1（92-96）；`OnUsageError` 退 1（77-80）；编译错误退 1（225-233） | `--on-error=bogus` rc=1、`--max-record-bytes=abc/0` rc=1、`--ast+--jsonl` rc=1、`--unquoted+--jsonl` rc=1、语法错误 rc=1、旧模式 `--on-error/--max-record-bytes` rc=1、`-e`+位置 rc=1 |
| 2 | 记录错误（含超长行） | stop 首错 `return 2`；skip 终退 2（330-364、375-377） | 坏 JSON stop rc=2、skip rc=2、超长行 rc=2 |
| 3 | 流读写/序列化错误 | 读错误/写错误/序列化错误 `return 3`（325-327、367-373） | `>/dev/full` rc=3 |

## 核对结论

累计 JSONL 需求 req-001..req-035 与 `jp.go` 实现、`jp_test.go`/`test/cases/jsonl.bats` 测试、`README.md` 文档逐项一致，退出码 0/1/2/3 语义落实正确，未发现实现层回归。唯一发现为测试代码层面的 bats 用例 fd 3 冲突（详见 rule_review 报告「发现的问题」），不影响 `go test` 与实现正确性。
