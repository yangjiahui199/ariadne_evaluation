# 本地 review 记录

- 计划：`jp-jsonl-mode`（`artifacts/dev-flow/requirement-plans/plan.json`）
- 结论：实现阶段通过，待 CI 验证（`implemented_pending_ci`）

## 逐项 review

1. **一次编译（REQ-08 / AC-05）**：`jp.go` 中仅 `compileExpression` 内含一处 `jmespath.Compile` 调用，位于逐行循环（`processJSONL`）之前；`runJSONLFrom` 编译一次后把 `*jmespath.JMESPath` 传给循环复用。单测 `TestJSONLInvalidExpressionFailsBeforeReading` 用 `countingReader` 证明非法表达式在读取任何输入前即失败且无输出。
2. **流式（REQ-09 / AC-06）**：`processJSONL` 每记录 `json.Marshal` 后立即 `out.Write` + 换行，并在 `out` 实现 `Flush()` 时逐行 flush；生产路径 `out=os.Stdout` 无用户态缓冲，直接落盘。单测 `TestJSONLStreamsEachRecordImmediately` 用 `io.Pipe` 验证首条结果在后续输入到达前已可读。
3. **旧模式不变（REQ-11 / AC-08）**：`runJSON` 为原 `runMain` 主体的原样搬迁（`getExpression` 抽取不改语义），`--ast` 分支先于 `--jsonl` 判定，退出码 0/1/2/3 保持不变。`make test` 中既有 `search.bats`（11 项）与 JMESPath compliance 全部通过。
4. **空白行/物理行号/换行（REQ-05/06 / AC-03/07）**：有界逐行读取按 `\n` 切分并剥离 LF/CRLF，`bytes.TrimSpace` 跳过空白行但 `lineNo` 每记录自增。`TestJSONLBadJSONFailsWithLineNumber` 断言错误含 `line 3`（第 2 行为空白）。
5. **输出与 null（REQ-04 / AC-03）**：每行恒为 `json.Marshal` 紧凑 JSON，`--unquoted` 不生效，null 输入/结果输出 `null`。
6. **空输入（REQ-07 / AC-04）**：`TestJSONLEmptyAndWhitespaceInput` 断言空输入与全空白输入均无输出且退出 0。
7. **--on-error 语义与退出码（REQ-15..19）**：`validateOnError` 仅接受 stop|skip；`processJSONL` 按 onError 分派：stop 遇首个记录错误返回 2、skip 报行号跳过并维护 hadError 最终返回 2；流式读写/flush 错误始终返回 3；无错误返回 0。退出码 0/1/2/3 与 AC-12..16 一致。
8. **--max-record-bytes 解析与范围（REQ-20 / AC-17）**：新增 flag 默认 `1048576`，`validateMaxRecordBytes` 用 `strconv.Atoi` 解析并在 `1..67108864` 外（含非整数、0、负值、超上限）报用法错误返回 1。采用 StringFlag 手工校验（而非 IntFlag）的原因是：本仓库 `main` 忽略 `app.Run` 的返回错误，`IntFlag` 的 parse 失败会被 `flag` 层吞掉并以退出码 0 结束，无法满足“非整数 → 退出 1”；StringFlag 把取值校验收敛到业务代码，既满足 AC-17，又保持旧模式 flag 解析行为不变。
9. **有界读取与长度口径（REQ-21 / AC-18）**：`readRecordLine` 用 `bufio.Reader.ReadSlice('\n')` 配合 `appendBounded`（最多保留 `maxRecordBytes+1` 字节），长度按原始字节计算且 `trimLineTerminator` 剥离 LF/CRLF；长度 N 允许、N+1 报错；`len(bytes.TrimSpace(line))==0` 的空白行在超长检查之后才跳过，故空白行同样先做长度检查。`TestJSONLMaxRecordBytesBoundary`、`TestJSONLMaxRecordBytesCRLF`、`TestJSONLMaxRecordBytesBlankLine` 覆盖。
10. **超长行 stop/skip 有界丢弃（REQ-22 / AC-19）**：超长记录在 `readRecordLine` 中被分块读取并丢弃到行尾，`line` 仅保留 `maxRecordBytes+1` 字节，未整条累积内存；stop 报行号后立即返回 2（保留此前输出），skip 报行号后继续读下一条并最终返回 2。`TestReadRecordLineDoesNotAccumulateOverlongRecord`（100000 字节行 + max=10，断言仅保留 11 字节且下一条可读）与 `TestJSONLMaxRecordBytesStopAndSkipRecovery` 覆盖。
11. **旧模式显式 JSONL 专属选项（REQ-23 / AC-20）**：`runMain` 在非 `--jsonl` 下调用 `validateLegacyJSONLFlags`，用 `c.IsSet` 检测显式传入的 `--on-error`/`--max-record-bytes`（含合法值/默认值）并报用法错误返回 1；未显式传入时旧模式照常。`TestValidateLegacyJSONLFlags` 与 jsonl.bats 覆盖。
12. **不使用别名表（REQ-14 / AC-11）**：`grep -rn 'alias_k' jp.go jp_test.go test/` 无命中。
13. **范围（CON-01/03）**：改动仅 `jp.go`、`jp_test.go`、`test/cases/jsonl.bats`；未新增第三方依赖，未改动 `go.mod`/`go.sum`/`Makefile` 或其他业务文件。

## 实测覆盖率

- `go test -coverprofile=coverage.out ./...` → 总语句覆盖率 **54.9%**（基线 30.8%、--on-error 增量后 45.3%）。核心路径：`runJSONLFrom` 100%、`processJSONL` 81.5%、`readRecordLine` 100%、`trimLineTerminator` 100%、`decodeLine` 100%、`validateOnError`/`validateLegacyJSONLFlags`/`validateMaxRecordBytes` 100%；`main`/`runMain`/`runJSON`/`getExpression` 等 CLI 集成路径由 bats + JMESPath compliance 覆盖。不设额外阈值。

## 端到端子进程测试增量 review（REQ-26..31 / AC-23..28）

1. **子进程基础设施与清理（REQ-26 / AC-23/26）**：`buildJP` 用 `go build -o <t.TempDir()>/jp .` 在临时目录准备真实可执行文件（`go test` 工作目录即包源码目录，测试文件不会链接进产物）；`startJP` 用 `os/exec` 建立 `StdinPipe`/`StdoutPipe` 管道并 `Stderr` 捕获到 `bytes.Buffer`，`t.Cleanup` 兜底 `Kill`+`Wait`；`jpProc.finish` 关闭 stdin、`io.ReadAll` 读净 stdout 并 `Wait` 回收，读/写与进程退出均带 5s/15s 超时，无残留子进程与临时文件（`t.TempDir` 自动清理）。
2. **流式不依赖关闭 stdin（REQ-27 / AC-24）**：`TestJSONLEndToEndStreamsBeforeStdinClose` 写入首条完整记录后保持 stdin 开启，`readLineWithTimeout` 用 goroutine + select + 5s 超时读得首行 `{"a":1}`，该读发生在写入第二条记录与关闭 stdin 之前，证明生产路径 `os.Stdout`（无用户态缓冲）逐记录立即写出，不等 EOF、不整读入内存；随后写入第二条并关闭 stdin 验证剩余输出与退出码 0。
3. **skip 超长行恢复/物理行号/退出 2（REQ-28 / AC-25）**：`TestJSONLEndToEndSkipOverlongLineRecovers` 以 `--jsonl --on-error=skip --max-record-bytes=5` 注入 `1\n`、空白行、8 字节超长行 `"abcdef"`、`2\n`，断言 stdout=`1\n2\n`（超长行被有界丢弃、下一条正常记录仍被处理）、stderr 含 `line 3`（空白行计入物理行号）、退出码 2。
4. **保留原套件与旧模式不删断言（REQ-30 / AC-27）**：仅新增两个测试函数与辅助代码，未修改/删除任何既有 Go 单测与 bats 断言；`make test` 34 个 bats 用例（23 jsonl + 11 search）+ JMESPath compliance 全过，旧模式（非 --jsonl）行为不变。
5. **缺陷判定（REQ-31 / AC-28）**：端到端测试按既有实现全部通过，未暴露本轮需求（流式输出、skip 超长行恢复/物理行号/退出 2）相关实现缺陷，无需新增修复 TODO。
6. **无 alias_k*（REQ-14 / AC-11）**：`grep -rn 'alias_k' jp.go jp_test.go test/` 无命中。

## 实测覆盖率（本轮）

- `go test -count=1 -coverprofile=coverage.out ./...` → 总语句覆盖率 **54.9%**（与上轮一致；端到端测试启动的是未被插桩的独立 jp 二进制，不新增本包内语句覆盖）。不设额外阈值。

## 表达式入口与用法错误校验增量 review（REQ-32..40 / AC-29..38）

1. **位置表达式与 -e/--expr-file 入口（REQ-32/33 / AC-29/30）**：`getExpression` 保持不变——`-e/--expr-file` 非空时读取表达式文件，否则取第一个位置参数；`--jsonl` 分流到 `runJSONL` 后逐行求值并输出紧凑 JSON。`TestJSONLEndToEndExpressionEntries` 端到端验证两种入口输出一致（`"bar"`/`"baz"`），`jsonl.bats` 新增 `--expr-file` 用例（位置入口已由既有 `reads and evaluates records from stdin` 覆盖）。
2. **两种入口互斥（REQ-34 / AC-31）**：`validateJSONLUsage` 在 `runMain` 的 `--jsonl` 分支先于 `getExpression` 校验 `c.String("expr-file") != "" && len(c.Args()) > 0`，同时提供时向 stderr 报 `Cannot specify both a positional expression and --expr-file with --jsonl` 并退出 1；仅作用于 `--jsonl`，旧模式保持 `expr-file` 优先（`TestJSONLEndToEndExpressionEntries` 旧模式用例断言 `-e a b` 输出 `1` 而非报互斥错误）。
3. **JMESPath 语法错误（REQ-35 / AC-32）**：`--jsonl` 路径经 `runJSONLFrom -> compileExpression` 在读取输入前编译并失败退出 1；本轮将 `runJSON` 改为同样在 `jsonParser.Decode` 之前调用 `compileExpression`，使旧模式语法错误也在读取任何输入/写出任何输出前退出 1。`TestJSONLEndToEndSyntaxErrorExitsOne` 端到端验证 `--jsonl` 与旧模式对 `foo[` 均退出 1、无 stdout、stderr 非空；`jsonl.bats` 语法错误用例重定向 stderr 后断言 stdout 为空。
4. **--ast 与 --jsonl 互斥（REQ-36 / AC-33）**：`validateJSONLUsage` 检测 `c.Bool("ast")` 且 `--jsonl` 时报 `--ast is not valid with --jsonl` 退出 1；旧模式 `--ast` 分支保持不变（`TestJSONLEndToEndJSONLUsageErrors` 断言旧模式 `--ast foo` 退出 0 且输出含 `ASTField`）。
5. **实际开启的 --unquoted 与 --jsonl 互斥（REQ-37 / AC-34）**：`validateJSONLUsage` 用 `c.Bool("unquoted")` 判断（urfave/cli BoolFlag 的 EnvVar 在未显式传 flag 时也写入默认值，故 `JP_UNQUOTED=true` 同样返回 true），实际开启时报 `--unquoted is not valid with --jsonl` 退出 1；显式 `--unquoted=false` 返回 false 不报错。`TestJSONLEndToEndJSONLUsageErrors` 覆盖 `-u`、`JP_UNQUOTED=true`、`--unquoted=false`（退出 0 输出紧凑 JSON）三种情形；`TestValidateJSONLUsage` 直接覆盖 `validateJSONLUsage` 各分支。`jsonl.bats` 将既有 `--unquoted does not apply` 更新为 `--unquoted is rejected with --jsonl`（更新断言而非删除）。
6. **旧模式不变（REQ-38 / AC-35）**：`validateJSONLUsage` 仅在 `--jsonl` 分支调用；`validateLegacyJSONLFlags` 仍仅在非 `--jsonl` 分支调用；`getExpression` 优先级、`--ast`、`--unquoted` 与 `runJSON` 输出/退出码 0/1/2/3 保持不变。`make test` 中既有 `search.bats`（11 项，含 `--ast`、`-u`、`-e`、`Bad JMESPath expression`）与 JMESPath compliance 全过。
7. **README（REQ-39 / AC-36）**：README 新增 `JSONL Mode (--jsonl)` 章节，明确输入方式（stdin 默认 / `-f/--filename`）、流式输出、空白行处理、`--max-record-bytes` 字节长度限制、`--on-error` stop/skip 策略与退出码 0=成功、1=用法或表达式错误、2=记录错误、3=流读写错误。
8. **无 alias_k*（REQ-14 / AC-11）**：`grep -rn 'alias_k' jp.go jp_test.go test/ README.md` 无命中。

## 实测覆盖率（本轮）

- `go test -count=1 -coverprofile=coverage.out ./...` → 总语句覆盖率 **55.3%**（上轮 54.9%；本轮 `validateJSONLUsage` 直接单测 + 三个端到端子进程测试增量，端到端测试启动的是未被插桩的独立 jp 二进制，不新增本包内语句覆盖）。不设额外阈值。
