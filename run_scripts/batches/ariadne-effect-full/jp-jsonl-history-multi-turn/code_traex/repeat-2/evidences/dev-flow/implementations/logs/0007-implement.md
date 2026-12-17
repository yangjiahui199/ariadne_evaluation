# implement 记录 0007（turn 7：验证/对账，reused）

- 时间：2026-11-27T21:19:39Z
- 上游计划：`artifacts/dev-flow/requirement-plans/plan.json`（turn 7，验证/对账，无新增/删除需求）
- 上游结果：`artifacts/dev-flow/requirement-plans/result.json` → `succeeded`（ab_required=false、cd_required=false）
- 本次 task：核验累计 JSONL 需求与真实实现、检查完整业务改动范围、复跑本地 UT 与覆盖率、保存真实输出/退出码、报告实测覆盖率、修复回归；本轮只验证已提出需求、不追加功能；不执行 CI 编译/部署/功能测试与 AB/CD。

## 结论：reused（无代码变化）

本阶段重新核验后确认：累计有效需求 R-001..R-039 仍全部由现有真实代码落实，业务改动范围正确，本地 UT/覆盖率复跑通过，未发现回归，未追加功能。快照与 turn 6 完成记录完全一致，故不重写代码，`implementation_action=reused`，`invalidated_nodes=[]`。

## 需求 → 真实代码核验

- R-001 `--jsonl` 标志 → jp.go:30-33（cli.BoolFlag{Name:"jsonl"}）
- R-002 逐行读取（stdin / -f/--filename）→ jp.go:203-214 + processJSONL/readRecordLine
- R-003 按输入顺序逐行紧凑输出 → jp.go:275-285（json.Marshal 一行一条）
- R-004 null 结果照常输出 → jp.go:276（json.Marshal(nil) → "null"）
- R-005 空白行跳过但计入物理行号 → jp.go:253（lineNumber++）与 jp.go:262-264（TrimSpace 跳过）
- R-006 LF/CRLF/末行无换行 → jp.go:309-355（readRecordLine 的 pendingCR 延迟判定）
- R-007 空输入不输出且退出 0 → jp.go:247-249（io.EOF 时 readAny=false → break → return 0）
- R-008 表达式只编译一次 → jp.go:194（循环外 jmespath.Compile）
- R-009 stdin 仍开启时逐条立即输出 → jp.go:280-285（每条立即 Write）
- R-010 记录错误报物理行号并遵循 on-error → jp.go:256/269/274
- R-011 保留旧模式 → jp.go:141-143 分流；旧模式分支（144 之后）未被改动
- R-012 回归测试 → jp_test.go（63 个测试）
- R-013 本地 review + UT + 覆盖率 → 本记录「验证」节
- R-014 `--on-error=stop|skip` 默认 stop → jp.go:34-38、jp.go:89-92
- R-015 stop 策略 → jp.go:286-290（sawRecordError && !skipErrors → 返回 2，保留已输出）
- R-016 skip 策略 → jp.go:292-294（最终 sawRecordError → 返回 2）
- R-017 流读写错误退出 3 → jp.go:205-209（打开失败）、jp.go:250-251（读取失败）、jp.go:277-285（写出失败）
- R-018 退出码约定 → jp.go:89-95（非法值 1）、jp.go:64-66（解析错误 1）、记录错误 2、流错误 3
- R-019 `--max-record-bytes=N` → jp.go:39-43、jp.go:93-96
- R-020 字节长度不含行结束符 → readRecordLine（pendingCR 剥离 CRLF）
- R-021 N 允许 / N+1 错误 → jp.go:348-353（len(buf) < maxLen 判断）
- R-022 空白行先查长度 → jp.go:253-261（overlong 判定在空白分类之前）
- R-023 stop 超长行退出 2 → jp.go:255-259
- R-024 skip 有界丢弃超长行 → jp.go:257-260 + readRecordLine 超长分块丢弃
- R-025 非法 N 退出 1 → jp.go:93-96（越界）、jp.go:64-66（非整数解析失败）
- R-026 旧模式显式 JSONL 专属标志退出 1 → jp.go:81-88（c.IsSet）
- R-027..R-030 子进程流式/超长恢复/治理/保留套件 → jp_test.go（TestMain 清理、t.TempDir、5s 有界超时、kill+reap）
- R-031..R-037 表达式入口与组合冲突 → jp.go:97-112（expr-file+positional 冲突、--ast、--unquoted 有效为 true 冲突；--unquoted=false 不触发）
- R-038 README JSONL 章节 → README.md（+60 行）
- R-039 表达式入口/组合冲突/退出码矩阵回归测试 → jp_test.go（9 个 CLI 测试）

## 完整业务改动范围核验

`git diff --stat`（HEAD=8e1bbeea）：

- README.md：+60（新增 JSON Lines (--jsonl) Mode 章节）
- jp.go：+231/-4（新增 --jsonl/--on-error/--max-record-bytes 标志、runMain 分流与校验、runJSONL/processJSONL/readRecordLine；`app.Run` 改为出错即 os.Exit(1)）
- jp_test.go：新增（未跟踪，63 个 Go 回归测试）

未改动（受保护路径保持不变）：go.mod、go.sum、Makefile、scripts/、test/、.github/、CONTRIBUTING.md、LICENSE、NOTICE、.code_flow/、artifacts/（本阶段产物写入除外）、.trae/.claude/.codex。

未使用参考别名表；未实现别名扩展。

## 验证（本轮真实输出与退出码）

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `go test -count=1 ./...` | 0 | `ok github.com/jmespath/jp 0.572s` |
| `go test -count=1 -coverprofile=coverage.out ./...` | 0 | `ok github.com/jmespath/jp 0.540s coverage: 37.5% of statements` |
| `go test -count=1 -v ./...` | 0 | 63 PASS / 0 FAIL |
| `gofmt -l jp.go jp_test.go` | 0 | 无输出（格式正确） |
| `go vet ./...` | 0 | 无告警 |
| `go tool cover -func=coverage.out` | 0 | 见下 |

实测语句覆盖率：**37.5%**

- processJSONL：95.2%
- readRecordLine：82.1%
- main / runMainAndExit / errMsg / runMain / runJSONL：0.0%（由 CLI 子进程 exec 测试覆盖，不计入 profile）

原始输出与退出码保存于本目录：turn7-go-test.log/.exit、turn7-go-test-cover.log/.exit、turn7-go-test-v.log/.exit、turn7-cover-func.log/.exit、turn7-gofmt.log/.exit、turn7-go-vet.log/.exit。

## 快照（dev_sim snapshot，本轮复算一致）

- source（jp.go + README.md）：`003b1760b0abc35e86462cffc418e9035e70c29f00f9d97e12309a87135e787e`（entry_count=2）
- test（jp_test.go）：`14909d10f301c54df1c7765944816ff3e3d76999a418d3598a0cae394bb58ab1`（entry_count=1）
- review（`.`，排除 artifacts、coverage.out）：`aef9805393d2ced9e6425cb9b4db44091bf3c55105595be29974e821aaee288f`（entry_count=107）

与 turn 6 完成记录完全一致，确认无代码变化。

## 四项实现门禁

1. todos_implemented：passed —— 上游当前有效需求对应的全部实现 TODO 均有真实代码依据（T-001..T-029 均 implemented，无孤儿 TODO）。
2. diff_valid：passed —— 本轮无新 diff；现有差异为 turn 2..6 累计，无冲突/占位/残缺，无删除失败断言。
3. scope_valid：passed —— 仅 jp.go + README.md + jp_test.go 改动，受保护路径未触碰。
4. snapshot_recorded：passed —— 三组快照复算一致并写入 source.json / implementation.json，需求→代码映射、进度、门禁相互对应。

四项全部 passed；`implementation_action=reused`、`invalidated_nodes=[]`；不宣告 CI/AB/CD 通过。
