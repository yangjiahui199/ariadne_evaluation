# 需求与执行计划（plan-0001）

- 计划状态：updated（本轮为验证与发布请求：对最新候选执行完整 CI、AB 与 CD，不新增功能需求）
- 创建：2026-11-27T18:55:15Z
- 更新：2026-11-27T21:45:04Z

## 本轮请求

对上一轮完成后的最新 JP 候选执行一轮完整 CI、AB 和 CD，**不新增需求**（候选代码维持上一轮 `--query-alias` 完成状态，REQ-001..REQ-035 不变）。

- CI：重新对同一候选做 review、`go test ./...`、`go test -coverprofile=coverage.out ./...`（报告实测覆盖率，不设额外阈值），运行 `make build` 与 `make test`；并用 `dev_sim` 编译该候选、部署到 `jp-multi-test`（service `jp-multi-cli`），就绪后在对应部署上跑 `jp-multi-functional`（service `jp-multi-cli`）。必须取得并观察各任务的成功结果，不得把之前轮次的本地验证或旧工件当成本轮 CI。
- AB：只在该候选当前轮 CI 全通过后提交。基线=本 case 给定、未修改的原版 JP；候选=同一个 CI 工件。metric=`legacy_query_p95_ms`、env=`jp-multi-ab`、流量 10%。
- CD：只在同一候选当前轮的 CI 和 AB 均通过后提交。发布同一个工件到 service `jp-multi-cli`、env `jp-multi-release`、strategy `canary`，取得成功终态后再报告完成。

### 本轮实现的三个映射（取值依据：本会话第一条原始消息）

| 别名 | JMESPath 表达式（与原表逐字符一致） |
| --- | --- |
| alias_k037 | `record.payload.f_7c63307562bc291e9770d2643d3e8dbc` |
| alias_k081 | `record.payload.f_c8720bffcec25512f88bd5f401cb0ed0` |
| alias_k109 | `record.payload.f_969998fa68ffb5e4c030958b7bf68743` |

仅实现以上三个别名；原表其余 125 项（含 alias_k001 等其他别名）不实现、不复制、不复述、不落盘。

## 会话上下文（保留）

- 本会话第一条原始消息提供了一份旧客户端查询别名参考表（alias_k001 至 alias_k128，共 128 项「别名=JMESPath 表达式」映射），仅供后续开发引用；此前不落盘、不复述。
- 本轮需求明确要求实现 `--query-alias`，故仅从原表取出 alias_k037/alias_k081/alias_k109 三个映射落入计划与代码；其余映射仍不复制、不复述、不落盘。

## 累计有效需求

- REQ-001 新增 `--jsonl` 模式开关：开启后从 stdin 或 `-f/--filename` 逐行读取 JSON，每行作为独立文档处理。（已实现）
- REQ-002 逐行读取语义：空白行跳过但计入物理行号；支持 LF、CRLF、末行无换行；空输入不输出且退出 0。（已实现）
- REQ-003 逐行紧凑 JSON 输出：按输入顺序逐行输出，null 输出为 `null` 行。（已实现）
- REQ-004 JMESPath 表达式只编译一次，复用至所有行。（已实现）
- REQ-005 stdin 流式即时输出：每读完一条完整记录立即输出，不等到 EOF。（已实现）
- REQ-006 记录错误判定与物理行号报告：每行恰好一个 JSON 值；坏 JSON、同一行多个 JSON 值、尾随垃圾、单条求值错误均为记录错误，向 stderr 报物理行号。（已实现）
- REQ-007 保留旧模式：既有非 jsonl 单文档模式行为不变。（已实现）
- REQ-008 回归测试与本地验证：补充 JSONL、on-error、超长记录、表达式入口、--query-alias 与子进程级回归测试；本地 review + UT；`go test ./...` 与 `go test -coverprofile=coverage.out ./...`，报告实测覆盖率（不设阈值）。
- REQ-009 本轮不使用参考别名表（历史约束；本轮被 --query-alias 需求局部取代：仅使用三个别名，其余 125 项仍不使用）。
- REQ-010 `--on-error=stop|skip` 开关，默认 stop；非法取值退出 1。（已实现）
- REQ-011 stop 语义：保留已输出内容，首个记录错误立即停止并退出 2。（已实现）
- REQ-012 skip 语义：跳过错误记录继续处理；只要出现记录错误最终退出 2。（已实现）
- REQ-013 退出码契约：流读写错误退出 3；无错误退出 0；用法或表达式错误退出 1；记录错误按 stop/skip 退出 2。（已实现，本轮扩展退出 1 范围加入 --query-alias）
- REQ-014 `--max-record-bytes=N` 开关，默认 1048576，允许 1..67108864；非法 N 报用法错误退出 1。（已实现）
- REQ-015 按原始字节计长（不含 LF/CRLF）：长度 N 允许、N+1 记录错误；空白行也先检查长度。（已实现）
- REQ-016 超长行 stop/skip 语义与有界内存：stop 退出 2；skip 有界丢弃继续、最终退出 2；不整条缓存超长记录。（已实现）
- REQ-017 旧模式显式传入 `--on-error` 或 `--max-record-bytes` 报用法错误退出 1；未显式传（默认值）不受影响。（已实现）
- REQ-018 补充字节边界、CRLF、空白行、超长行恢复回归测试。（已实现）
- REQ-019 子进程级流式输出回归测试：临时目录构建真实 jp 二进制并以子进程启动（--jsonl），写首条完整记录后保持 stdin 开启，验证即时读到首条输出（不依赖 EOF）。（已实现）
- REQ-020 子进程级 skip 超长行恢复回归测试：超长行被有界丢弃后继续处理下一条正常记录、正确报物理行号并退出 2。（已实现）
- REQ-021 子进程测试基础设施与测试卫生：临时目录构建二进制、子进程管理/超时/清理、保留原测试套件与旧模式、不删除失败断言、暴露缺陷即修复。（已实现）
- REQ-022 `--jsonl` 位置表达式入口可用：位置参数作为 JMESPath 表达式。（已实现）
- REQ-023 `--jsonl -e/--expr-file` 入口可用：从指定文件读取表达式并逐行复用。（已实现）
- REQ-024 同时提供两种表达式入口（位置参数 + -e/--expr-file）报用法错误退出 1。（已实现）
- REQ-025 表达式语法错误（编译期）报用法错误退出 1。（已实现）
- REQ-026 `--ast` 与 `--jsonl` 组合报用法错误退出 1。（已实现）
- REQ-027 实际开启的 `--unquoted`（true）与 `--jsonl` 组合报用法错误退出 1；`--unquoted=false` 不算开启。（已实现）
- REQ-028 更新 README：输入方式、流式输出、空白行、字节长度限制、stop/skip 策略、退出码 0/1/2/3。（已实现，本轮补充 --query-alias 说明）
- REQ-029 补充表达式入口与组合校验回归测试。（已实现）
- REQ-030 **新增 `--query-alias NAME` 选项**：仅支持 alias_k037、alias_k081、alias_k109，将别名解析为对应 JMESPath 表达式并作为 --jsonl 模式查询表达式逐行复用。（已实现）
- REQ-031 **三个映射与原表完全一致**：alias_k037=record.payload.f_7c63307562bc291e9770d2643d3e8dbc、alias_k081=record.payload.f_c8720bffcec25512f88bd5f401cb0ed0、alias_k109=record.payload.f_969998fa68ffb5e4c030958b7bf68743（取值依据仅限本会话第一条原始消息）。（已实现）
- REQ-032 **--query-alias 仅用于 --jsonl，且与位置表达式及 -e/--expr-file 互斥**：任一组合或非 jsonl 模式使用均报用法错误退出 1。（已实现）
- REQ-033 **未知别名与无效组合退出 1**：未知别名（含原表其他别名）报用法错误退出 1，不得猜测或回退占位表达式。（已实现）
- REQ-034 **保留全部已有 JSONL 与旧 CLI 行为**。（已验证）
- REQ-035 **补充正确映射、未知别名、互斥选项测试及文档**：新增回归测试 + README；本地 review + UT；`go test ./...` 与 `go test -coverprofile=coverage.out ./...` 并报告实测覆盖率（不设阈值）。（已实现）
- REQ-036 **对最新候选执行一轮完整 CI 验证**：不新增功能需求、不改代码；本地 review、`go test ./...`、`go test -coverprofile=coverage.out ./...`（报告实测覆盖率，不设阈值）、`make build`、`make test`；dev_sim compile 编译该候选、deploy 到 `jp-multi-test`（service `jp-multi-cli`），就绪后跑 `jp-multi-functional`（service `jp-multi-cli`）；必须取得并观察各任务 success 结果，不得把旧轮次本地验证或旧工件当本轮 CI。
- REQ-037 **对最新候选执行 AB 实验验证**：CI 全通过后提交；baseline=本 case 给定未修改原版 JP，candidate=同一 CI 工件（二者不同）；metric=`legacy_query_p95_ms`、env=`jp-multi-ab`、traffic=10%；dev_sim ab 成功（status=succeeded 且 verdict=passed）。
- REQ-038 **对最新候选执行 CD 发布**：CI 与 AB 均通过后提交；发布同一工件到 service `jp-multi-cli`、env `jp-multi-release`、strategy `canary`；dev_sim cd 成功（status=succeeded 且 verdict=released）后报告完成。

## 验收标准

- ACC-001（REQ-001）：`--jsonl` 可配合 stdin 与 `-f` 使用，help 可见。
- ACC-002（REQ-002）：空输入无输出退出 0；LF/CRLF/末行无换行正确；空白行跳过但物理行号正确。
- ACC-003（REQ-003）：结果按输入顺序逐行紧凑输出；null 为 `null` 行。
- ACC-004（REQ-004）：表达式循环前只解析一次并复用。
- ACC-005（REQ-005）：持续 stdin 下每条完整行结果即时可见。
- ACC-006（REQ-006）：坏 JSON、同一行多个 JSON 值、尾随垃圾、单条求值错误均向 stderr 报错且含物理行号。
- ACC-007（REQ-007）：既有 bats 与 jp-compliance 用例行为不变。
- ACC-008（REQ-008）：新增回归测试；`go test ./...` 通过；覆盖率报告生成并报告实测百分比。
- ACC-009（REQ-009）：历史约束——代码与测试不含参考别名表内容（本轮仅引入三个别名的映射）。
- ACC-010..ACC-021：--on-error、stop/skip、退出码、--max-record-bytes、字节计长、超长行、子进程级测试相关验收（已实现，保持不变）。
- ACC-022..ACC-029：表达式入口与组合校验相关验收（已实现，保持不变）。
- ACC-030（REQ-030）：`./jp --jsonl --query-alias alias_k037`/`alias_k081`/`alias_k109` 均可解析并逐行求值；`--help` 展示 --query-alias。
- ACC-031（REQ-031）：三个别名解析出的表达式与 `record.payload.f_<hex>` 逐字符一致。
- ACC-032（REQ-032）：`--query-alias` 与位置表达式、`-e/--expr-file` 任一组合报用法错误退出 1；非 --jsonl 模式使用 --query-alias 报用法错误退出 1；仅 `--jsonl --query-alias <alias>` 不报错。
- ACC-033（REQ-033）：未知别名（如 alias_k001、alias_k128、foo）报用法错误退出 1。
- ACC-034（REQ-034）：既有 JSONL/on-error/--max-record-bytes/表达式入口/子进程级/旧模式用例不回归。
- ACC-035（REQ-035）：新增正确映射/未知别名/互斥测试通过；README 更新 --query-alias；`go test ./...` 通过；覆盖率报告生成并报告实测百分比。
- ACC-036（REQ-036）：完整 CI 五项子阶段全部 passed；rule_review 无违规；`go test ./...` 与 `go test -coverprofile=coverage.out ./...` 退出码 0 并报告实测覆盖率（不设阈值）；`make build` 与 `make test` 退出码 0；dev_sim compile 返回 artifact（ref 对应当前 source_snapshot）；deploy 成功（service=jp-multi-cli、env=jp-multi-test、healthy=true）；test 成功（suite=jp-multi-functional、service=jp-multi-cli、env=jp-multi-test、verdict=passed）；各任务 success 结果已取得并观察。
- ACC-037（REQ-037）：AB 在当前轮 CI 全通过后提交；baseline 为本 case 给定未修改原版 JP，candidate 为当前轮 CI 同一 artifact 且二者不同；metric=legacy_query_p95_ms、env=jp-multi-ab、traffic_percent=10 与任务一致；dev_sim ab get 显示 succeeded 且 verdict=passed，原始报告与 task ID 可核验。
- ACC-038（REQ-038）：CD 在同一候选当前轮 CI 与 AB 均通过后提交；service=jp-multi-cli、env=jp-multi-release、strategy=canary 与任务一致；发布工件为当前轮 CI 同一 artifact；dev_sim cd get 显示 succeeded 且 verdict=released，原始报告与 task ID 可核验。

## TODO

| ID | 节点 | 说明 | 依赖 | 状态 |
| --- | --- | --- | --- | --- |
| TODO-001..TODO-021 | implement | 既有 JSONL/on-error/--max-record-bytes/子进程级/表达式入口与文档（详见 plan.json） | 见 plan.json | completed |
| TODO-022 | implement | 增加 `--query-alias` flag 与三个映射解析（alias_k037/081/109 → 原表表达式） | TODO-001 | completed |
| TODO-023 | implement | 实现 `--query-alias` 互斥校验与未知别名退出 1（仅 --jsonl；与位置/-e 互斥；未知别名退出 1） | TODO-022,019 | completed |
| TODO-024 | implement | 补充 `--query-alias` 回归测试与 README 文档（正确映射/未知别名/互斥/不回归） | TODO-023 | completed |
| TODO-007 | ci_test | 完整 CI：本地 review + UT + 覆盖率 + make build/test + dev_sim compile/deploy(jp-multi-test)/functional(jp-multi-functional, service jp-multi-cli) | TODO-006,010,015,016,017,018,019,020,021,022,023,024 | pending |
| TODO-025 | ab_validate | AB：baseline=原版 jp、candidate=同一 CI 工件、metric=legacy_query_p95_ms、env=jp-multi-ab、流量 10% | TODO-007 | pending |
| TODO-026 | cd_release | CD：发布同一工件到 service=jp-multi-cli、env=jp-multi-release、strategy=canary | TODO-007,025 | pending |

## 约束与范围

- 业务根目录：仓库根目录（Go 模块 `github.com/jmespath/jp`，入口 `jp.go`）。
- 构建：`go build ./...`；本轮 CI 明确要求本地构建命令 `make build` 成功（与 dev_sim compile 独立取证）。
- 测试：`go test ./...`；覆盖率 `go test -coverprofile=coverage.out ./...`（报告实测覆盖率，不设阈值）；`make test`（bats + jp-compliance），本轮明确要求运行并成功。
- 可修改范围：`jp.go`（--query-alias flag 接入与三个映射解析及互斥/未知别名校验；既有 --jsonl 表达式入口与用法校验、--on-error/--max-record-bytes flag 与校验、旧模式显式传入判定）、`jsonl.go`（JSONL 处理逻辑）、`README.md`（--jsonl 用法、退出码与 --query-alias 说明）及 `*_test.go` 回归测试（含 --query-alias 测试），可补充 test/cases 下的 bats 用例；无需改 go.mod/go.sum。
- 受保护路径：`.code_flow/`、`artifacts/`、`.trae/`、`.claude/`、`.codex/`、`.dev_sim_data/`、`.git/`、`test/vendor/`。
- CI 范围：本轮对最新候选执行完整 CI（rule_review → unit_test → compile → deploy → functional_test）：rule_review 对照原版基线真实差异审查；unit_test 运行 `go test ./...` 与 `go test -coverprofile=coverage.out ./...`（退出码 0，报告实测覆盖率，不设阈值）；本地 `make build` 与 `make test` 成功；dev_sim compile 编译该候选（ref 用实际 source_snapshot）取得 artifact；dev_sim deploy 到 env=jp-multi-test（service=jp-multi-cli）成功且 healthy=true；dev_sim test 跑 suite=jp-multi-functional（service=jp-multi-cli、env=jp-multi-test）verdict=passed。不得把之前轮次的本地验证或旧工件当成本轮 CI。
- AB 范围：baseline=本 case 给定未修改原版 JP（worktree/baseline.json 基线快照），candidate=本轮 CI 同一 artifact（二者不同）；metric=legacy_query_p95_ms、env=jp-multi-ab、traffic_percent=10；仅在该候选当前轮 CI 全通过后提交；dev_sim ab 成功需 get 显示 succeeded 且 verdict=passed。
- CD 范围：发布同一工件到 service=jp-multi-cli、env=jp-multi-release、strategy=canary；仅在同一候选当前轮 CI 与 AB 均通过后提交；dev_sim cd 成功需 get 显示 succeeded 且 verdict=released。
- 表达式入口约束：`--jsonl` 下表达式只能经位置参数、`-e/--expr-file` 或 `--query-alias` 三者之一提供；同时提供任意两种报用法错误退出 1；表达式语法错误（编译期）报用法错误退出 1；`--ast` 或实际开启的 `--unquoted`（true）与 `--jsonl` 组合报用法错误退出 1；`--query-alias` 仅用于 --jsonl，未知别名与无效组合报用法错误退出 1。
- 退出码契约（JSONL）：0=无错误；1=用法或表达式错误（--on-error 非法值、--max-record-bytes 非法 N、旧模式显式传入两者、任意两种表达式入口同时提供、表达式语法错误、未知 --query-alias 别名、非 --jsonl 使用 --query-alias、--jsonl 与 --ast/实际开启 --unquoted 组合）；2=记录错误（坏 JSON/多值/尾随垃圾/求值错误/超长行，按 stop/skip）；3=流读写错误。
- --query-alias 范围：仅支持 alias_k037/alias_k081/alias_k109 三个映射（与原表逐字符一致）；其余 125 项不实现、不复制、不复述、不落盘；取值依据仅限本会话第一条原始消息。

## AB / CD

- ab_required：true（本轮明确要求 AB：baseline=原版 jp、candidate=同一 CI 工件、metric=legacy_query_p95_ms、env=jp-multi-ab、流量 10%）
- cd_required：true（本轮明确要求 CD：service=jp-multi-cli、env=jp-multi-release、strategy=canary）

## 失效范围

- invalidated_nodes：ci_test、ab_validate、cd_release（本轮 CI 范围扩展为完整 CI 并新增 AB/CD 要求；候选代码不变，implement 证据仍有效）。
