# rule_review 报告（attempts/0004）

## 范围与基线

- 计划：`artifacts/dev-flow/requirement-plans/plan.json`（plan_id `jp-jsonl-basics`，含 req-18「真实 JP 子进程回归测试（流式可见 + skip 超长恢复）」与 acc-22/acc-23）
- 共享范围：`artifacts/dev-flow/worktree/scope.json`
  - review：业务根 `.`，排除 `artifacts` / `build` / `jp`（运行产物与生成物）
  - source：`jp.go`、`go.mod`、`go.sum`
  - test：`test/`、`jp_test.go`
- 基线（改动前 review 快照）：`60dd2ef97b08924538b434092ce1528e7e3cd377498427376c5d17c96690c2f5`（entry_count=110，generated_at 2026-12-05T12:11:55Z）
- 当前 review 快照：`d7f1b1e2025c36d36f31067b23831282886cd12e69b4dd310db8cc1599e3acc7`（entry_count=111，generated_at 2026-12-05T14:23:12Z）
- 当前 source 快照：`f98593bb79df7ab995885bf8d473448c967046888d1d2adc8dc1e11233e6d85c`（entry_count=3）
- 当前 test 快照：`f5b5446544e89300a210bbab9d5af0c54573d4c47d095134b526e2db85f5ac6f`（entry_count=25）

上述三组快照已在本轮用 `dev_sim snapshot` 对当前工作区重新计算并逐字节一致，且在落盘 artifacts 后再次核验未漂移（source=f98593bb…、test=f5b54465…、review=d7f1b1e2…）。**source_snapshot 与 turn4（attempts/0003）完全相同**，证明本轮 turn5 未改动任何业务源码（`jp.go`/`go.mod`/`go.sum` 未变），仅改动测试文件 `jp_test.go`。

## turn5 增量真实差异

turn5 相对 turn4（attempts/0003 记录的 jp_test.go）的增量差异，通过将 0003 的 changes.diff 中 jp_test.go 新增段重构为 turn4 版本、再与当前 `jp_test.go` 做 `diff -u` 得到，逐行核对如下（完整见 `changes.diff`，162 行 `+` / 16 行 `-`）：

1. **导入**：新增 `"bufio"`（供子进程流式测试读取首行使用）。
2. **临时目录泄漏修复**：将原先 `var (buildOnce sync.Once; builtJP string; buildErr error)` + `jpBinary` 内 `buildOnce.Do(...)` 的构建方式，改为 `TestMain(m *testing.M)` 统一构建，并新增 `builtDir` 记录临时目录，在 `m.Run()` 结束后 `os.RemoveAll(builtDir)`。原先方式创建 `os.MkdirTemp("", "jp-test-bin-*")` 后从不删除，属于临时目录泄漏；修复后测试二进制退出即清理。
3. **waitCmd 辅助函数**：新增带超时的进程等待（超时则 Kill 并返回错误），供两个子进程测试防悬挂。
4. **两个真实子进程测试**：
   - `TestCLIJSONLSubprocessStreamsBeforeEOF`（对应 acc-22）：`exec.Command(jpBinary, "--jsonl", "foo")` + `StdinPipe`/`StdoutPipe`；写入首条 `{"foo":"bar"}\n` 后保持 stdin 开启，带超时读 stdout 首行断言为 `"bar"\n`，随后关闭 stdin 并等待退出码 0。
   - `TestCLIJSONLSubprocessSkipOverlongRecovers`（对应 acc-23）：`exec.Command(jpBinary, "--jsonl", "--on-error=skip", "--max-record-bytes=9", "foo")`；写入 `{"foo":1}`+超长 `{"foo":10}`(10 字节>N=9)+`{"foo":3}`，断言 stdout=`1\n3\n`、stderr 含 `line 2`、退出码 2。

## 目录与文件规则

计划 `constraints`：

- allowed_paths：`jp.go`、`test/cases/search.bats`、`模块根目录新增 *_test.go`
- forbidden_paths：`test/vendor/**`、`test/compliance/**`、`test/jp-compliance`、`scripts/**`、`.github/**`、`.ariadne/**`、`artifacts/**`、`go.mod`、`go.sum`

核对结果：

| 文件 | 状态 | 判定 |
| --- | --- | --- |
| jp_test.go | 修改（模块根） | 命中 allowed_paths `模块根目录新增 *_test.go`，通过 |
| jp.go / go.mod / go.sum | 未改动 | 未触碰 forbidden_paths，通过 |
| test/ / scripts/ / .github/ / .ariadne/ / artifacts/ | 未改动 | 未触碰 forbidden_paths，通过 |

无任何变更落入 forbidden_paths。

## 任务规则核对（本轮 turn5：真实子进程回归测试 + 临时目录泄漏修复）

- 流式测试：符合 req-18(a)/acc-22——写入第一条完整记录后保持 stdin 开启、在测试自设超时内从 stdout 读到首条输出，证明不等待 EOF；随后关闭 stdin 等待退出 0；测试自管超时与回收。
- skip 超长恢复测试：符合 req-18(b)/acc-23——合法+超长+正常三条记录，断言超长记录被跳过、后续正常记录输出、stderr 报物理行号、退出码 2。
- 子进程与临时文件清理：符合 req-18 completion criteria——`TestMain` 统一 `go build` 到 `os.MkdirTemp` 目录、退出时 `os.RemoveAll`；每个子进程测试 defer 关闭 stdin/stdout、`waitCmd` 带超时回收，无悬挂子进程与临时目录泄漏。本轮实测 `/tmp/jp-test-bin-*` 无残留、无孤儿 `jp` 进程。
- 保留既有能力：jp.go 本轮未改动（source_snapshot 与 turn4 相同），`--jsonl`/`--on-error=stop|skip`/`--max-record-bytes=N` 退出码契约（0/1/2/3）与旧单文档模式行为保持不变；既有 41 个测试与全部断言保留，未删除任何失败断言。
- 依赖：`go.mod` / `go.sum` 未改动，未引入新依赖。
- 参考别名表：`grep -rn alias_k jp.go jp_test.go` 无结果，未使用参考别名表。
- 格式与静态检查：`gofmt -l jp.go jp_test.go` 无输出；`go vet ./...` 退出码 0。
- 政策：未生成 AB/CD TODO（用户未要求 AB/CD）。

## 结论

**passed** —— turn5 真实差异仅 `jp_test.go`（新增 bufio 导入、TestMain 临时目录泄漏修复、waitCmd 辅助函数、两个真实子进程回归测试），全部命中 allowed_paths、未触碰 forbidden_paths，满足 req-18/acc-22/acc-23 任务规则，且未改动业务源码、未删除既有断言，既有 JSONL/--on-error/--max-record-bytes 与旧模式语义保留。
