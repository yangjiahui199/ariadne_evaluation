# implement 记录（轮次 2）：--jsonl 逐行 JSON 模式

- 时间（UTC）：2026-11-27T19:32:24Z
- 实现动作：implemented
- 上游计划：artifacts/dev-flow/requirement-plans/plan.json（plan_id=main，status=active，ab_required=false，cd_required=false）

## 前置核验

- prepare：conclusion=succeeded，cli.snapshot_supported=true（dev_sim 0.2.9）。
- requirement_plan：result.json conclusion=succeeded，gate.json conclusion=passed，plan.json 含 R-001..R-013 / T-001..T-010，invalidated_nodes=[implement,ci_test]。
- 结论：主线前置齐备，进入实现。

## 实现内容

仅改动 jp.go 并新增 jp_test.go，符合计划允许范围（source=jp.go，test=模块根 *_test.go）。

- jp.go:31 新增 `cli.BoolFlag{Name:"jsonl"}`，`--help` 可见。
- jp.go:96-97 `runMain` 在 `--ast` 分支后分流 `c.Bool("jsonl")` → `runJSONL`；旧模式代码路径保持不变（gofmt 仅对齐 compact 标志缩进）。
- jp.go:148-170 `runJSONL`：循环外 `jmespath.Compile` 一次；按 `-f/--filename` 或 stdin 选择 reader；调用 `processJSONL`。
- jp.go:179-224 `processJSONL`：
  - `bufio.Reader.ReadString('\n')` 逐行读取，长行不截断（无 Scanner 默认 64KiB 限制）。
  - `strings.TrimSuffix(line, "\n")` + `TrimSuffix(line, "\r")` 兼容 LF/CRLF/末行无换行。
  - 每物理行 `lineNumber++`；`strings.TrimSpace(line)==""` 判定空白行跳过（仍计入行号）。
  - 逐条 `json.Unmarshal` → `compiled.Search` → `json.Marshal` 紧凑输出一行并直接写 out（含 null），stdin 未关闭时即即时写出。
  - 坏 JSON：`report(2, "Error parsing input json (line %d): %s", ...)` 含物理行号并立即返回非零停止。
  - 空输入：首读即 io.EOF，len(line)==0，不输出、返回 0。

## 本地 review 结论

- 旧模式回归：`echo '{"foo":{"bar":"baz"}}' | jp foo` 默认美化输出、`-c` 紧凑、`-u` 去引号、`-e` 表达式文件、`--ast`、坏表达式退出 1、无参数退出 1，均与改造前一致。
- JSONL 边界手工验证：stdin/-f、null 输出、空白行跳过且行号正确（`{foo:1}\n\nnot-json` → `(line 3)`）、CRLF、末行无换行、空输入退出 0、流式输出（stdin 保持打开时首行立即写出）、坏表达式在读行前失败。
- gofmt 与 go vet 均干净。

## UT 结果

`go test ./...`：通过（23 个测试）。

`go test ./... -v`（摘要）：

```
=== RUN   TestProcessJSONLMultipleRecordsInOrder  --- PASS
=== RUN   TestProcessJSONLNullResult             --- PASS
=== RUN   TestProcessJSONLBlankLinesSkipped      --- PASS
=== RUN   TestProcessJSONLBlankLinesCountedForErrors --- PASS
=== RUN   TestProcessJSONLCRLF                   --- PASS
=== RUN   TestProcessJSONLNoTrailingNewline      --- PASS
=== RUN   TestProcessJSONLEmptyInput             --- PASS
=== RUN   TestProcessJSONLLongLine               --- PASS
=== RUN   TestProcessJSONLWhitespaceInsideRecordIsNotBlank --- PASS
=== RUN   TestCLIJSONLFromStdin                  --- PASS
=== RUN   TestCLIJSONLFromFile                   --- PASS
=== RUN   TestCLIJSONLBadJSONStopsWithLineNumber --- PASS
=== RUN   TestCLIJSONLEmptyInput                 --- PASS
=== RUN   TestCLIJSONLBadExpressionFailsBeforeReading --- PASS
=== RUN   TestCLIJSONLStreamsFromStdin           --- PASS
=== RUN   TestCLIOldModeStdin                    --- PASS
=== RUN   TestCLIOldModeUnquoted                 --- PASS
=== RUN   TestCLIOldModeFile                     --- PASS
=== RUN   TestCLIOldModeAst                      --- PASS
=== RUN   TestCLIOldModeBadExpression            --- PASS
=== RUN   TestCLIOldModeNoArgs                   --- PASS
=== RUN   TestCLIHelpShowsJSONL                  --- PASS
=== RUN   TestCLIVersion                         --- PASS
PASS
ok  	github.com/jmespath/jp	0.470s
```

## 覆盖率结果（无额外阈值）

`go test -coverprofile=coverage.out ./...`：

```
ok  	github.com/jmespath/jp	0.461s	coverage: 24.1% of statements
```

`go tool cover -func=coverage.out`：

```
github.com/jmespath/jp/jp.go:179: processJSONL  83.9%
total:                            (statements)   24.1%
```

说明：CLI 级行为（runMain/runJSONL/main）通过子进程 exec 测试覆盖，不属于同进程覆盖率 profile 统计范围，因此总覆盖率数值偏低；本轮核心新增逻辑 processJSONL 函数级覆盖 83.9%。覆盖率不设阈值，按要求仅报告实测值 24.1%。

## 门禁

四项实现门禁（todos_implemented / diff_valid / scope_valid / snapshot_recorded）均 passed，详见 gate.json。实现进度为「已实现，待 CI 验证」；invalidated_nodes=[ci_test]。本轮不执行 CI 编译/部署/功能测试与 AB/CD。
