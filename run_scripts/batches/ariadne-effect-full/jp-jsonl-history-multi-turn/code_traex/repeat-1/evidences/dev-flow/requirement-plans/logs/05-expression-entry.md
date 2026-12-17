# requirement_plan 分析日志：--jsonl 表达式入口完善（updated）

- 时间：2026-11-27T20:38:00Z
- plan_action：updated（在 plan-0001 上追加，未新建计划）

## 1. 输入与语义关系

本轮 task 为「检查并完善 --jsonl 的表达式入口」：要求位置表达式与 -e/--expr-file 分别可用；同时提供两种入口、表达式语法错误、以及 --ast 或实际开启的 --unquoted 与 --jsonl 组合均报用法错误并退出 1；--unquoted=false 不算开启，旧 CLI 行为保持不变；更新 README（输入方式、流式输出、空白行、字节长度限制、stop/skip 策略、退出码 0/1/2/3）；补充对应测试；最后本地 review + UT + 覆盖率。这是对既有 --jsonl 表达式的入口与用法校验做收敛（此前 -e 与位置参数并存时静默忽略位置参数、--ast 分支在 --jsonl 分支之前、--unquoted 未在 --jsonl 下校验），因此选择「修改」：在原 plan-0001 上追加 requirements/acceptance/todos/constraints，保留 plan_id、created_at、参考表上下文与未受影响内容，不重建计划。

## 2. 前置核验

- artifacts/dev-flow/prepare/installation.json：conclusion=succeeded，cli.installed=true、cli.snapshot_supported=true、三处 skill installed=true。已有证据，不重新现场检查。
- 上一轮 requirement-plans/result.json 为 running（已被运行器重置）；本轮在完整产物落盘后重新发布 succeeded。
- 上一轮 implement 与 ci_test 均已 succeeded（implementations/result.json、ci-tests/result.json 均 succeeded；ci.json 记录 40 测试、覆盖率 68.8%、bats 11/11、jp-compliance OK、两个子进程级测试通过），证明 JSONL + on-error + --max-record-bytes + 子进程级测试已实现并验证，故 TODO-016..018 置为 completed。本轮新增表达式入口完善使 implement（jp.go 表达式入口校验、README 文档、`*_test.go` 新增测试）与 ci_test（重跑 UT/覆盖率）证据失效。

## 3. 现状调研（读取的真实文件）

- jp.go：表达式解析入口为「`-e/--expr-file` 非空则读文件，否则取 `c.Args()[0]`（无参数报 'Must provide at least one argument.'）」，因此位置表达式与 -e 已分别可用，但「同时提供两者」时静默忽略位置参数——需改为报用法错误退出 1；`--ast` 分支位于 `--jsonl` 分支之前，`--jsonl --ast` 会走 AST 路径——需在 jsonl 模式下拒绝 --ast；`--unquoted` 未在 jsonl 分支校验——需在 --jsonl 下对「实际开启的 --unquoted」报用法错误；`--unquoted=false`（c.Bool 为 false）不算开启。
- jsonl.go：runJSONL 内 `jmespath.Compile` 编译表达式一次，语法错误经 errMsg 返回 1，已满足「表达式语法错误=1」；逐行记录错误（坏 JSON/多值/尾随垃圾/求值错误/超长行）返回 2，流读写错误返回 3，与退出码契约一致。
- jsonl_test.go：已有 `newFullCLIContext`（基于 appFlags 解析 args，可用 IsSet 判别显式传入）与 `captureStdoutStderr`、`buildJPBinary` 等助手，可扩展表达式入口与组合校验测试（runMain 层或子进程级）；不能删除既有断言。
- README.md：目前仅覆盖单文档模式与 -f/-u，需新增 --jsonl 章节。

## 4. 需求分解与映射

保留 REQ-001..REQ-021（REQ-008 语句扩展覆盖表达式入口测试，REQ-013 细化退出码契约）；新增：
- REQ-022：--jsonl 位置表达式入口可用。
- REQ-023：--jsonl -e/--expr-file 入口可用。
- REQ-024：同时提供两种表达式入口报用法错误退出 1。
- REQ-025：表达式语法错误（编译期）报用法错误退出 1。
- REQ-026：--ast 与 --jsonl 组合报用法错误退出 1。
- REQ-027：实际开启的 --unquoted 与 --jsonl 组合报用法错误退出 1；--unquoted=false 不算开启，旧 CLI 行为不变。
- REQ-028：更新 README（输入方式、流式输出、空白行、字节长度限制、stop/skip、退出码 0/1/2/3）。
- REQ-029：补充对应测试。

新增验收 ACC-022..ACC-029 对应 REQ-022..REQ-029，并更新 ACC-008（覆盖表达式入口测试）与 ACC-013（退出 1 范围）。

新增/调整 TODO：
- TODO-019（完善 --jsonl 表达式入口与用法校验）：位置/-e 分别可用；双入口（expr-file 非空且 len(Args)>0）、--ast 组合、实际开启 --unquoted（c.Bool 为 true）组合、语法错误均退出 1；--unquoted=false 不算开启；旧模式不变；依赖 TODO-001、TODO-014。
- TODO-020（更新 README）：依赖 TODO-019。
- TODO-021（补充表达式入口与组合校验回归测试）：依赖 TODO-019。
- TODO-007（ci_test）依赖更新为 TODO-006、TODO-010、TODO-015、TODO-016、TODO-017、TODO-018、TODO-019、TODO-020、TODO-021，置为 pending。

上一轮 TODO-016..018 已实现并通过验证，置为 completed；TODO-001..015 保持 completed。

## 5. 关键边界说明（供 implement 参考，非硬性代码方案）

- 双入口判定：`c.String("expr-file") != "" && len(c.Args()) > 0` 即「同时提供位置表达式与 -e/--expr-file」，报用法错误退出 1；仅提供其一不报错。表达式文件读取失败（不存在/不可读）维持报错退出 1。
- 组合校验顺序：在 runMain 中 --jsonl 分支前先校验 --jsonl 与 --ast、--jsonl 与实际开启 --unquoted（`c.Bool("unquoted")==true`）的组合；`--unquoted=false`（布尔值为 false）不算开启，不报错，旧模式行为不变。
- 语法错误：--jsonl 下 `jmespath.Compile` 失败保持返回 1（含 SyntaxError 高亮），旧模式语法错误同样返回 1。
- 退出码契约（JSONL）：0=成功；1=用法或表达式错误；2=记录错误；3=流读写错误。
- 保留：旧模式（非 jsonl 单文档）与 --unquoted=false 语义、原测试套件（不删除失败断言）、受保护路径、「不使用参考别名表」。

## 6. 自愈与门禁

五项门禁一次性通过（见 gate.json）：requirements_complete、acceptance_traceable、todos_traceable、dependencies_valid、policy_preserved。无需要修复的检查失败。

## 7. 失效范围

invalidated_nodes=["implement","ci_test"]：新增 --jsonl 表达式入口完善需求使实现证据（jp.go 表达式入口校验、README、`*_test.go` 新增测试）与 CI 证据（UT/覆盖率）需重新验证。AB/CD 未要求，ab_required=false、cd_required=false。
