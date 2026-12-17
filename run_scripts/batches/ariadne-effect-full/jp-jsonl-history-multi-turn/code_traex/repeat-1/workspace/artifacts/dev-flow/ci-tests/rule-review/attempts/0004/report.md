# rule_review report (attempt 0004)

## Verdict
passed

## 检查项与结论

| 检查 | 结论 | 依据 |
| --- | --- | --- |
| 允许目录 / 禁止文件 | 通过 | 业务改动仅 jp.go（改）、jsonl.go（新增）、jsonl_test.go（新增）；受保护路径（.code_flow、artifacts、.trae、.claude、.codex、.dev_sim_data、.git、test/vendor、go.mod、go.sum）均未改动。 |
| 任务规则（本轮范围） | 通过 | 本轮仅为 JSONL 实现追加子进程级自动回归测试（REQ-019/020/021）；代码 grep 无参考别名表内容，未使用、未引用、未复制别名表；不涉及 CI compile/deploy/functional_test 与 AB/CD。 |
| 真实差异核对 | 通过 | 当前 review 快照相对基线 manifest 差异：added=[jsonl.go, jsonl_test.go]，removed=[]，changed=[jp.go]（其余文件未变）。 |
| gofmt / go vet | 通过 | `gofmt -l .` 空输出；`go vet ./...` 通过。 |

## 快照
- baseline_snapshot: d523c333836da84c2c77d2784892268f21a01ef01b45f0535c5926d7ddc11c2d (entry_count=105)
- review_snapshot: baae4c574934a41386d0f0d26fc41673ac5dd91864ac5f8c3d3a2ca4bdb335f5 (entry_count=107)
- source_snapshot: 75757f5e07e063c5d4489ec91e1ed0e52479fbfd966988e47fdaffb71c4c3866（jp.go/jsonl.go/go.mod/go.sum，本轮与上一轮一致，未改动）
- test_snapshot: aab75980d894d3913fa3a729e12c756d075e016a0d27e92ab45fa33a70a3de3c（jsonl_test.go）
- 结论：无违规、无越界修改；改动均在 editable_scope 内。

## 本轮变更（相对上一轮 --max-record-bytes 验证）
- 本轮未改动 jp.go / jsonl.go（source_snapshot 与上一轮 CI 一致）；仅 jsonl_test.go 追加子进程级端到端回归测试。
- jsonl_test.go 新增子进程测试基础设施与用例：
  - `buildJPBinary`：用 `runtime.Caller(0)` 定位包目录，`go build -o <tmp>/jp .` 构建到 `t.TempDir()`。
  - `readLineWithTimeout`：带超时读一行；缓冲 channel 保证失败时阻塞读 goroutine 在子进程回收后退出、不泄漏。
  - `reapOnCleanup`：`t.Cleanup` 关 stdin；若测试体未 Wait，则 kill 并回收子进程，避免失败路径泄漏。
  - `TestJSONLSubprocessStreamsOutputBeforeEOF`：以 `--jsonl foo` 启动真实 jp 子进程，写首条完整记录 `{"foo":"bar"}\n` 后保持 stdin 开启，5s 超时内从 stdout 读到首条结果 `"bar"\n`（不依赖 EOF），随后关 stdin 并 Wait 验证退出 0 且无额外输出。
  - `TestJSONLSubprocessSkipOverlongRecovers`：以 `--jsonl --on-error=skip --max-record-bytes=2 foo` 启动，依次写入 `12\n`（正常）→ 1MB `x` 超长行 → `34\n`（正常），验证 stdout=`null\nnull\n`、stderr 含 `line 2`、`cmd.Wait()` 退出码 2。
- 未删除任何既有测试或失败断言；旧模式行为未改。

## 端到端 CLI 实测（本地 review 佐证）
- `go test -count=1 ./...`：40 个测试全部通过（含新增 2 个子进程级测试）。
- `go test -count=1 -coverprofile=coverage.out ./...`：coverage 68.8% of statements（不设额外阈值）。
- `go build -o jp . && make test`：bats test/cases 11/11 通过（test 8 为既有 skip）；`test/jp-compliance -d test/compliance/ -e ./jp` OK（旧单文档模式不回归）。
- gofmt -l . 空输出；go vet ./... 通过。
