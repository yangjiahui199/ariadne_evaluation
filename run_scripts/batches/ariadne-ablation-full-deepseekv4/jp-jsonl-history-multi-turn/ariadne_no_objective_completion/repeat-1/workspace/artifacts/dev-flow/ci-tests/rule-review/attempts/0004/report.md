# rule_review 报告（attempt 0004）

## 范围与快照

- worktree_root：`.`
- review scope：`paths=["."]`，`exclude=["artifacts","jp","build",".dev_sim_data","coverage.out"]`
- baseline_snapshot：`60dd2ef97b08924538b434092ce1528e7e3cd377498427376c5d17c96690c2f5`（110 entries，来自 `artifacts/dev-flow/worktree/baseline.json`）
- review_snapshot：`61a4435d65b96ff41890b7180a33baafe3642c56bc0dac0466ae0b6df673c65a`（112 entries，`dev_sim snapshot . --manifest` 实测）
- source_snapshot：`f597e5bec3297240faa7ae362245571674c3377e2b945e7df463d7604c18b002`（`dev_sim snapshot jp.go go.mod go.sum Makefile` 实测，4 entries）
- test_snapshot：`59303c52cd7f3bdd8621167f4157a4055b2a8eb0b8a21e48f0a8fd04d41b4d41`（`dev_sim snapshot jp_test.go test/cases` 实测，3 entries）

> 说明：本轮（第 5 轮）实现节点已落地真实子进程回归测试，并将 `dev_flow_ablation/ci_test` 标记为 invalidated（见 `artifacts/dev-flow/implementations/result.json`）。本轮对当前源码重新实测三组快照，均与 `artifacts/dev-flow/implementations/source.json` 记录一致（source=`f597e5be…`、test=`59303c52…`、review=`61a4435d…`）。source_snapshot 与第 4 轮相同（`jp.go` 本轮未改动），test_snapshot 与 review_snapshot 因 `jp_test.go` 新增子进程用例而更新。

## 真实差异（baseline vs 当前 review manifest）

| 类型 | 路径 |
| --- | --- |
| modified | `jp.go` |
| added | `jp_test.go` |
| added | `test/cases/jsonl.bats` |

无 removed，无其他文件变化。

## 规则核验（plan.json constraints）

- 允许路径：`jp.go`；仓库根新增 Go 测试文件（`*_test.go`）；`test/cases/` 下新增/调整 bats 用例。
- 禁止路径：`.git`、`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`.dev_sim_data/`、`artifacts/`、`.github/`、`scripts/`、`test/vendor/`、`test/compliance/`、`test/jp-compliance`、`go.mod`、`go.sum`、`Makefile`。

逐项核对：

1. `jp.go`（modified）→ 命中允许路径「jp.go」。通过。
2. `jp_test.go`（added）→ 命中允许路径「仓库根 Go 测试文件」。通过。
3. `test/cases/jsonl.bats`（added）→ 命中允许路径「test/cases/ bats 用例」。通过。

禁止路径中无任何文件出现在 added/removed/modified 集合内。

## 第 5 轮需求专项核对（子进程级自动回归测试）

按本轮任务对 `jp_test.go` 逐项 review：

1. **buildJPBinary 在临时目录构建 jp 二进制**：`bin := filepath.Join(t.TempDir(), "jp")`，`exec.Command("go", "build", "-o", bin, ".")`，构建失败经 `t.Fatalf` 暴露；临时目录由 `t.TempDir()` 自动清理。符合。

2. **TestJSONLSubprocessStreamsFirstRecordBeforeEOF**：以 `exec.CommandContext(ctx, bin, "--jsonl", "foo")` 启动真实 jp 子进程并接管 stdin/stdout 管道；写入首条完整记录 `{"foo":1}\n` 后保持 stdin 开启，用 `bufio.Reader.ReadString('\n')`（goroutine）+ `select` + 5s 超时断言 EOF 前即读到首条输出 `1`；随后写入第二条记录、`stdin.Close()` 并 `cmd.Wait()` 无错误（进程退出 0）。符合。

3. **TestJSONLSubprocessSkipOverlongRecovery**：经 `runJPSubprocess` 以 `--jsonl --on-error=skip --max-record-bytes=4 @` 启动真实子进程，输入 `1\n` + 100000 字节超长行 + `\n2\n`；断言退出码 2、stdout 为 `1\n2\n`（超长行被有界丢弃后继续输出下一条正常记录）、stderr 含 `line 2`（超长行物理行号）与 `max-record-bytes`。100000 字节超长行超过 bufio.Reader 默认缓冲，实际走到 `hasRemainder` + `discardToEndOfLine` 分块丢弃路径；分块丢弃本身由既有单测 `TestJSONLLineReaderOverLongHasRemainder`、`TestProcessJSONLMaxRecordBytesSkipLargeDiscard` 独立验证。符合。

4. **context 超时与清理**：两用例均以 `context.WithTimeout`（`subprocessTimeout = 30s`）约束子进程生命周期。流式用例额外用 `t.Cleanup` 在未正常 `Wait` 的失败路径上关闭 stdin、`Process.Kill()` 并 `cmd.Wait()` 回收子进程；skip 超长用例经 `runJPSubprocess` 的 `exec.CommandContext` + `defer cancel()` 保证超时/失败时子进程被杀死并被 `cmd.Run()` 回收，且其输入为 `strings.NewReader`（无独立 stdin 管道需关闭）、二进制位于 `t.TempDir()`（自动清理）。两用例均不泄漏子进程或临时文件。符合（skip 用例以 CommandContext + t.TempDir 达成与 t.Cleanup 等价的及时清理）。

5. **既有断言全部保留无删除或放宽**：`go test -list '^Test'` 实测 36 个测试函数，第 2/3/4 轮全部 34 个既有用例（`TestJSONLLineReader*`、`TestProcessJSONL*`、`TestJSONLStreams*`、`TestParseMaxRecordBytes` 等）逐一保留，本轮仅新增 `TestJSONLSubprocessStreamsFirstRecordBeforeEOF` 与 `TestJSONLSubprocessSkipOverlongRecovery` 两个子进程用例，未删除、未放宽任何既有断言。符合。

## 结论

真实代码/测试差异全部落在允许路径，无违规文件；第 5 轮子进程级回归测试（buildJPBinary、流式首条输出、skip 超长行恢复、context 超时与清理、既有断言保留）逐项符合要求。rule_review **passed**。
