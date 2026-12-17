# implement 日志：子进程级端到端自动回归测试（REQ-019..REQ-021 / TODO-016..018）

- 时间：2026-11-27T20:24:49Z（UTC）
- 计划：plan-0001（requirement-plans/plan.json）
- 动作：updated（在既有 --jsonl + --on-error + --max-record-bytes 实现上追加子进程级回归测试）

## 实现要点

- jsonl_test.go 新增子进程测试基础设施：
  - `buildJPBinary`：用 `runtime.Caller(0)` 定位包目录，`go build -o <tmp>/jp .` 在 `t.TempDir()` 内构建真实 jp 二进制，避免对工作目录的假设。
  - `readLineWithTimeout`：带超时读一行，超时即 `t.Fatalf`；缓冲 channel 保证失败时阻塞的读 goroutine 在子进程被回收后退出、不泄漏。
  - `reapOnCleanup`：`t.Cleanup` 关闭 stdin；若 `cmd.ProcessState == nil`（测试体未 Wait），kill 并回收子进程，避免失败路径泄漏子进程。
- `TestJSONLSubprocessStreamsOutputBeforeEOF`：`exec.CommandContext`（30s 超时）以 `--jsonl foo` 启动真实 jp；经 `StdinPipe` 写 `{"foo":"bar"}\n` 后保持 stdin 开启，`readLineWithTimeout(5s)` 从 `StdoutPipe` 读到首条结果 `"bar"\n`（不依赖 EOF，验证 REQ-005 流式即时输出）；随后关 stdin 并 Wait 验证退出 0、无额外 stdout/stderr。
- `TestJSONLSubprocessSkipOverlongRecovers`：以 `--jsonl --on-error=skip --max-record-bytes=2 foo` 启动；依次写入 `12\n`（正常）、1MB `x` 超长行、`34\n`（正常）；关 stdin 后读 stdout=`null\nnull\n`（超长行被有界丢弃、下一条正常记录仍被处理）、stderr 含 `line 2`、`cmd.Wait()` 退出码 2（`*exec.ExitError`，ExitCode()==2）。

## 缺陷核验

两个子进程测试在现有实现上直接通过，未暴露需要修复的 jp.go/jsonl.go 缺陷；因此本轮不改动业务实现，仅新增回归测试。未删除任何既有测试或失败断言。

## 本地 review 与验证

- gofmt -l *.go：clean
- go vet ./...：passed
- go build ./...：passed
- go test -count=1 ./...：ok（40 个测试全部通过）
- go test -coverprofile=coverage.out ./...：coverage 68.8% of statements
  - main 0.0%、appFlags 100.0%、runMainAndExit 0.0%、errMsg 100.0%、runMain 50.0%、runJSONL 50.0%、resolveOnError 100.0%、resolveMaxRecordBytes 100.0%、errMsgTo 100.0%、processJSONL 86.4%、readJSONLRecord 96.9%
  - 子进程级测试运行真实 jp 二进制，其内部执行不计入本测试进程的覆盖率口径（main/runMainAndExit 仍 0.0%）。
- test/vendor/bats/libexec/bats test/cases：11/11 ok（旧模式/help/version 不回归）
- test/jp-compliance -d test/compliance/ -e ./jp：OK（旧单文档模式不回归）

## 快照

- source_snapshot：75757f5e07e063c5d4489ec91e1ed0e52479fbfd966988e47fdaffb71c4c3866（jp.go/jsonl.go/go.mod/go.sum，本轮未改动）
- test_snapshot：aab75980d894d3913fa3a729e12c756d075e016a0d27e92ab45fa33a70a3de3c（jsonl_test.go）
- review_snapshot：baae4c574934a41386d0f0d26fc41673ac5dd91864ac5f8c3d3a2ca4bdb335f5（. 根目录，排除 artifacts/coverage.out/.git/.dev_sim_data/jp/build）
- test/review 生成时间：2026-11-27T20:24:49Z

## 结论

实现阶段四项门禁（todos_implemented / diff_valid / scope_valid / snapshot_recorded）全部 passed；实现进度为“已实现，待 CI 验证”，invalidated_nodes=["ci_test"]。本轮未执行 CI compile/deploy/functional_test 与 AB/CD；未使用旧客户端查询别名参考表。
