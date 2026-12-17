# requirement_plan 分析日志：追加 --on-error 错误处理需求（updated）

- 时间：2026-11-27T19:30:00Z
- plan_action：updated（在 plan-0001 上追加，未新建计划）

## 1. 输入与语义关系

本轮 task 为「在已有 JSONL 实现上增加 --on-error=stop|skip」，是对上一轮 JSONL 需求的补充与细化，而非全新需求集。因此选择「修改」：在原 plan-0001 上追加/细化 requirements、acceptance、todos、constraints，保留 plan_id、created_at、参考表上下文及未受影响的 REQ-001..REQ-005、REQ-007、REQ-008、REQ-009。

## 2. 前置核验

- artifacts/dev-flow/prepare/installation.json：conclusion=succeeded，cli.installed=true、cli.snapshot_supported=true、三处 skill installed=true。已有证据，不重新现场检查。
- 上一轮 requirement-plans/result.json 为 running（已被运行器重置）；本轮在完整产物落盘后重新发布 succeeded。
- 上一轮 implement 与 ci_test 均已 succeeded（implementations/result.json、ci-tests/result.json 均 succeeded），证明 --jsonl 基础能力已实现并验证。

## 3. 现状调研（读取的真实文件）

- jp.go：已含 --jsonl BoolFlag，runMain 在 ast 分支后调用 runJSONL；现有 flags：compact/-c、jsonl、filename/-f、expr-file/-e、unquoted/-u、ast。无 --on-error。
- jsonl.go：runJSONL 编译表达式一次后调用 processJSONL；逐行用 bufio.Reader.ReadString + strings.TrimRight + json.Unmarshal；坏 JSON 报错退出 2（含行号）；求值错误经 errMsgTo 退出 1；读/写错误经 errMsgTo 退出 1。现状与退出码契约（记录错误 2、流错误 3、非法选项 1）存在差异，且无 skip 语义、无「每行恰好一个 JSON 值」显式校验（json.Unmarshal 对多值/尾随垃圾会报通用解析错误，但需统一为记录错误并报行号）。
- jsonl_test.go：既有 15 项 JSONL 测试，覆盖基础输出/null/空行/CRLF/末行无换行/坏 JSON 停止/行号/流式输出等。
- go.mod：urfave/cli v1.22.5、go-jmespath v0.4.0，无需改动。

## 4. 需求分解与映射

保留 REQ-001..REQ-005、REQ-007、REQ-008、REQ-009；细化 REQ-006（坏 JSON/多值/尾随垃圾/求值错误 → 记录错误 + 物理行号）；新增：
- REQ-010：--on-error=stop|skip，默认 stop，非法值退出 1。
- REQ-011：stop 语义（保留已输出、首错即停、退出 2）。
- REQ-012：skip 语义（跳过继续、存在记录错误最终退出 2）。
- REQ-013：退出码契约（流读写错误 3、无错误 0、非法选项 1）。

新增验收 ACC-010..ACC-013 对应 REQ-010..REQ-013，并更新 ACC-006 覆盖四类记录错误。

新增/调整 TODO：
- TODO-005（记录错误检测与行号）：每行恰好一个 JSON 值，建议 json.Decoder 解析后校验无尾随内容；依赖 TODO-002、TODO-004。
- TODO-008（--on-error 开关与校验）：jp.go 增加 StringFlag（默认 stop），非法值退出 1；依赖 TODO-001。
- TODO-009（stop/skip 与退出码契约）：依赖 TODO-005、TODO-008。
- TODO-010（on-error 回归测试）：依赖 TODO-009。
- TODO-007（ci_test）依赖更新为 TODO-006、TODO-010。

已完成 TODO-001..004、006 保留为 completed（未受影响）；受影响的 TODO-005 及新增 TODO-008/009/010 与 TODO-007 置为 pending。

## 5. 关键边界说明（供 implement 参考，非硬性代码方案）

- 每行应恰好解析一个 JSON 值：用 json.Decoder 解析该行，随后再 Decode 一次确认 io.EOF（或校验无尾随非空白），从而区分「同一行多个 JSON 值」「尾随垃圾」与「合法单值」。
- 记录错误（坏 JSON/多值/尾随垃圾/求值错误）统一报物理行号到 stderr；stop 退出 2，skip 跳过并最终退出 2。
- 流读写错误（ReadString/Read 非 EOF 错误、Write 错误）始终停止并退出 3。
- 无错误退出 0；--on-error 非法值退出 1（在读取输入前校验）。
- 旧模式（单文档）与 --jsonl 默认行为（无 --on-error 时等价 stop）保持不变。

## 6. 自愈与门禁

五项门禁一次性通过（见 gate.json）：requirements_complete、acceptance_traceable、todos_traceable、dependencies_valid、policy_preserved。无需要修复的检查失败。

## 7. 失效范围

invalidated_nodes=["implement","ci_test"]：新增 on-error 需求使上一轮 JSONL 实现的错误处理与退出码及 CI 证据需重新验证。AB/CD 未要求，ab_required=false、cd_required=false。
