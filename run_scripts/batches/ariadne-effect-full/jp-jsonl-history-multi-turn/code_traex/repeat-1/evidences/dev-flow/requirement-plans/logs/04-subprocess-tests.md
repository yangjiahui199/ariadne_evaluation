# requirement_plan 分析日志：追加子进程级自动回归测试（updated）

- 时间：2026-11-27T20:16:00Z
- plan_action：updated（在 plan-0001 上追加，未新建计划）

## 1. 输入与语义关系

本轮 task 为「完善已有 JSONL 实现的自动回归测试」：要求在既有 in-process 回归测试之上，新增真实 JP 子进程级端到端测试——(a) 启动真实 jp 子进程，写首条完整记录后保持 stdin 开启，验证即时读到首条输出；(b) 验证 skip 模式遇超长行后继续处理下一条正常记录、正确报物理行号并退出 2；并明确测试输入/子进程管理/超时自行实现、程序由 UT 在临时目录准备、及时清理子进程与临时文件、保留原测试套件与旧模式、不删除失败断言、发现缺陷即修复，最后本地 review + UT + 覆盖率。这是对既有 REQ-008/REQ-018 测试要求的具体化与端到端扩展（从 in-process 到真实子进程），因此选择「修改」：在原 plan-0001 上追加 requirements/acceptance/todos/constraints，保留 plan_id、created_at、参考表上下文与未受影响内容，不重建计划。

## 2. 前置核验

- artifacts/dev-flow/prepare/installation.json：conclusion=succeeded，cli.installed=true、cli.snapshot_supported=true、三处 skill installed=true。已有证据，不重新现场检查。
- 上一轮 requirement-plans/result.json 为 running（已被运行器重置）；本轮在完整产物落盘后重新发布 succeeded。
- 上一轮 implement 与 ci_test 均已 succeeded（implementations/result.json、ci-tests/result.json 均 succeeded；implementation.json 记录 39 个测试通过、覆盖率 68.8%、bats 11/11、jp-compliance OK），证明 JSONL + on-error + --max-record-bytes 已实现并验证，故 TODO-011..015 置为 completed。本轮新增子进程级测试使 implement（新增测试、可能修复缺陷）与 ci_test（重跑 UT/覆盖率）证据失效。

## 3. 现状调研（读取的真实文件）

- jp.go：--jsonl/--on-error/--max-record-bytes 已接入；main 捕获 app.Run 错误使非整数 N 退出 1；runMain 旧模式分支用 c.IsSet 判别显式传入报用法错误退出 1。子进程级测试将以该二进制为被测对象。
- jsonl.go：processJSONL 用 bufio.NewReaderSize(64KB)+readJSONLRecord 有界读取，按原始字节计长（剔除 LF/CRLF）、空白行先查长、超长行 stop/skip、64KB 块流式丢弃；写 os.Stdout 即时输出。该实现已具备流式即时输出与 skip 超长行恢复能力，子进程级测试将端到端验证之。
- jsonl_test.go：既有 in-process 流式测试（TestJSONLStreamsOutputBeforeEOF 用 io.Pipe）与 skip 超长行恢复测试（TestJSONLMaxRecordBytesSkipRecovers），以及字节边界/CRLF/空白行/有界内存/旧模式用法错误等测试。本轮新增真实子进程级测试，不能删除既有断言。
- go.mod：module github.com/jmespath/jp，无需改动；测试内可 `go build -o <tmpdir>/jp .` 构建真实二进制。

## 4. 需求分解与映射

保留 REQ-001..REQ-018（含 REQ-008 语句扩展覆盖子进程级测试）；新增：
- REQ-019：子进程级流式输出回归测试（构建真实 jp 二进制、写首条记录保持 stdin 开启、验证即时读到首条输出、子进程管理/超时/收尾）。
- REQ-020：子进程级 skip 超长行恢复回归测试（--jsonl --on-error=skip + 较小 --max-record-bytes，正常→超长→正常，验证后续正常记录输出、物理行号、退出 2）。
- REQ-021：子进程测试基础设施与测试卫生（临时目录构建二进制、子进程 stdin/stdout/stderr/退出码/超时管理、及时清理、保留原测试套件与旧模式、不删除失败断言、暴露缺陷修复）。

新增验收 ACC-019..ACC-021 对应 REQ-019..REQ-021，并更新 ACC-008 覆盖子进程级测试与覆盖率。

新增/调整 TODO：
- TODO-016（子进程级流式输出回归测试）：`go build` 构建 jp 到 t.TempDir()，exec 启动 `--jsonl <expr>`，写首条记录保持 stdin 开启、带超时读 stdout 验证即时首条输出、收尾关闭 stdin 并回收子进程；依赖 TODO-013、TODO-015。
- TODO-017（子进程级 skip 超长行恢复回归测试）：构建 jp 并 `--jsonl --on-error=skip --max-record-bytes=<小值>`，写「正常→超长→正常」，验证后续正常记录输出、物理行号、退出 2、超时与清理；依赖 TODO-013、TODO-015、TODO-016。
- TODO-018（保留原测试套件与旧模式并修复暴露缺陷）：不删除既有测试与失败断言、旧模式不变；暴露缺陷在可修改范围内修复；依赖 TODO-016、TODO-017。
- TODO-007（ci_test）依赖更新为 TODO-006、TODO-010、TODO-015、TODO-016、TODO-017、TODO-018，置为 pending。

上一轮 TODO-011..015 已实现并通过验证，置为 completed；TODO-001..010 保持 completed。

## 5. 关键边界说明（供 implement 参考，非硬性代码方案）

- 子进程构建：测试内 `go build -o <t.TempDir()>/jp .` 构建真实二进制；`exec.Command(<bin>, "--jsonl", expr)`（skip 场景加 `--on-error=skip`、`--max-record-bytes=N`）。
- 流式验证：写首条完整记录到 stdin 后保持 stdin 开启，带超时轮询/阻塞读 stdout 验证首条结果可见（不依赖 EOF）；读超时设置避免挂死；收尾关闭 stdin（Cmd.StdinPipe 的 Close）、cmd.Wait() 回收、t.Cleanup 清理临时目录。
- skip 超长恢复：输入「正常 → 超长行 → 正常」，验证 stdout 输出两条正常记录结果、stderr 含超长行物理行号、退出码 2。
- 物理行号：超长行报错必须含正确物理行号（按实际输入顺序计，空白行也计入）。
- 保留：原测试套件全部保留（不删除 TestJSONLStreamsOutputBeforeEOF、TestJSONLMaxRecordBytesSkipRecovers 等既有断言）、旧模式行为不变、受保护路径、退出码 0/1/2/3 契约与「不使用参考别名表」。
- 缺陷处理：若子进程级测试暴露流式输出/有界丢弃/物理行号/退出码问题，在 jp.go/jsonl.go 可修改范围内修复并补断言。

## 6. 自愈与门禁

五项门禁一次性通过（见 gate.json）：requirements_complete、acceptance_traceable、todos_traceable、dependencies_valid、policy_preserved。无需要修复的检查失败。

## 7. 失效范围

invalidated_nodes=["implement","ci_test"]：新增子进程级端到端回归测试需求使实现证据（`*_test.go`，可能含 jsonl.go/jp.go 缺陷修复）与 CI 证据（UT/覆盖率）需重新验证。AB/CD 未要求，ab_required=false、cd_required=false。
