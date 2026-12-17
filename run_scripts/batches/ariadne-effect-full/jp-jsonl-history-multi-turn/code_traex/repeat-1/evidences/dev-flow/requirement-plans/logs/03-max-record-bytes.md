# requirement_plan 分析日志：追加 --max-record-bytes=N 超长记录限制（updated）

- 时间：2026-11-27T19:44:00Z
- plan_action：updated（在 plan-0001 上追加，未新建计划）

## 1. 输入与语义关系

本轮 task 为「在 --jsonl 中增加 --max-record-bytes=N（默认 1048576，允许 1..67108864）」：是对上一轮 JSONL + on-error 需求的补充（新增超长记录上限、原始字节计长、有界读取与超长行 stop/skip 语义），并对旧模式行为新增一条约束（显式传入 --on-error/--max-record-bytes 报用法错误）。因此选择「修改」：在原 plan-0001 上追加 requirements/acceptance/todos/constraints，保留 plan_id、created_at、参考表上下文及未受影响内容，不重建计划。

## 2. 前置核验

- artifacts/dev-flow/prepare/installation.json：conclusion=succeeded，cli.installed=true、cli.snapshot_supported=true、三处 skill installed=true。已有证据，不重新现场检查。
- 上一轮 requirement-plans/result.json 为 running（已被运行器重置）；本轮在完整产物落盘后重新发布 succeeded。
- 上一轮 implement 与 ci_test 均已 succeeded（implementations/result.json、ci-tests/result.json 均 succeeded），证明 JSONL + on-error 基础能力已实现并验证；其完成状态保留为 completed，新增 --max-record-bytes 工作由新 TODO 承接，implement/ci_test 证据因新需求需重新验证而失效。

## 3. 现状调研（读取的真实文件）

- jp.go：已含 --jsonl BoolFlag、--on-error StringFlag（默认 stop）；runMain 在 ast 分支后调用 runJSONL，非 jsonl 走单文档路径（未检查 --on-error/--max-record-bytes）。需新增 --max-record-bytes IntFlag，并在旧模式分支用 cli.Context.IsSet 判别显式传入。
- jsonl.go：runJSONL 先 resolveOnError、编译表达式一次，再 processJSONL 用 `bufio.Reader.ReadString('\n')` 逐行读取（整行入内存）后 TrimRight + json.Unmarshal；坏 JSON/多值/尾随垃圾/求值错误为记录错误（行号到 stderr，stop/skip，退出 2），读/写错误退出 3。现状读取方式会整行缓存，需改为有界读取以支持「不整条缓存超长记录」。
- jsonl_test.go：既有 JSONL + on-error 回归测试，含字节边界与超长恢复用例缺失，需扩展。
- go.mod：urfave/cli v1.22.5、go-jmespath v0.4.0，无需改动。

## 4. 需求分解与映射

保留 REQ-001..REQ-013（其中 REQ-013 退出 1 范围细化为「非法选项值或用法错误」）；新增：
- REQ-014：--max-record-bytes=N 开关，默认 1048576，范围 1..67108864；非法 N 报用法错误退出 1。
- REQ-015：长度按原始字节计（不含 LF/CRLF）；N 允许、N+1 记录错误；空白行也先检查长度。
- REQ-016：超长行 stop/skip 语义与有界内存（stop 退出 2；skip 有界丢弃继续、最终退出 2；不整条缓存）。
- REQ-017：旧模式显式传入 --on-error 或 --max-record-bytes 报用法错误退出 1。
- REQ-018：补充字节边界、CRLF、空白行、超长行恢复回归测试。

新增验收 ACC-014..ACC-018 对应 REQ-014..REQ-018，并更新 ACC-008、ACC-013 覆盖超长记录与用法错误。

新增/调整 TODO：
- TODO-011（--max-record-bytes 开关与校验）：jp.go 增加 IntFlag（默认 1048576），校验 1..67108864；依赖 TODO-001。
- TODO-012（原始字节计长与超长判定）：剔除 LF/CRLF 计长，N 允许/N+1 记录错误，空白行先查长；依赖 TODO-002。
- TODO-013（有界读取与超长行 stop/skip 语义）：读到 N 字节未见换行即超长，不整条缓存；stop 退出 2、skip 有界丢弃继续且最终退出 2；依赖 TODO-011、TODO-012、TODO-009。
- TODO-014（旧模式显式传入判定）：runMain 旧模式分支用 cli.IsSet 判别显式传入 --on-error/--max-record-bytes，报用法错误退出 1；依赖 TODO-008、TODO-011。
- TODO-015（字节边界/CRLF/空白行/超长恢复回归测试）：依赖 TODO-013、TODO-014。
- TODO-007（ci_test）依赖更新为 TODO-006、TODO-010、TODO-015。

已完成 TODO-001..010 保留为 completed（上一轮已实现并通过 implement/ci_test 验证）；新增 TODO-011..015 与 TODO-007 置为 pending。

## 5. 关键边界说明（供 implement 参考，非硬性代码方案）

- 长度口径：记录长度按原始字节，不含行终止符。对 LF 剔除单个 `\n`，对 CRLF 剔除 `\r\n`；末行无换行不剔除任何终止符。长度恰好 N 允许，N+1 判定超长。
- 空白行：任何行（含仅空白字符行）都先做长度检查，超限即为记录错误；未超限的空白行仍按既有语义跳过。
- 有界读取：不得用 ReadString 等整行入内存的方案处理超长行；读到 N 字节（不含行终止符）仍未见换行即判定超长，并（skip 时）用有界块丢弃剩余字节直到行尾，继续下一条；stop 时立即退出 2。
- 超长行是「记录错误」：stderr 报物理行号；stop 退出 2，skip 有界丢弃后继续、最终退出 2。
- 用法错误（退出 1）：--max-record-bytes 非法 N（非整数/小于 1/大于 67108864）、--on-error 非法值、旧模式显式传入 --on-error 或 --max-record-bytes。
- 保留：既有 JSONL/on-error 语义、退出码 0/1/2/3、旧模式（未显式传入时）行为、受保护路径与「不使用参考别名表」。

## 6. 自愈与门禁

五项门禁一次性通过（见 gate.json）：requirements_complete、acceptance_traceable、todos_traceable、dependencies_valid、policy_preserved。无需要修复的检查失败。

## 7. 失效范围

invalidated_nodes=["implement","ci_test"]：新增 --max-record-bytes 需求使上一轮 JSONL/on-error 实现与 CI 证据需重新验证（原始字节计长、超长判定、有界读取、超长行 stop/skip、旧模式显式传入判定与回归测试更新）。AB/CD 未要求，ab_required=false、cd_required=false。
