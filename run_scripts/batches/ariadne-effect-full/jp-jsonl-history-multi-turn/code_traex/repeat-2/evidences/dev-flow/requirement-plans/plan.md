# requirement plan

- plan_id: main
- plan_action: updated
- status: active

## 摘要

在 JP（`github.com/jmespath/jp`）CLI 中，`--jsonl` 逐行 JSON 模式已在 turn 2 实现并通过 CI：

- 从 stdin 或 `-f/--filename` 逐行读取 JSON 记录；
- 按输入顺序逐行输出紧凑 JSON（含 `null`）；
- 空白行跳过但计入物理行号；
- 支持 LF、CRLF 与末行无换行；
- 空输入不输出且退出 0；
- JMESPath 表达式只编译一次；
- stdin 仍开启时逐条立即输出（流式）；
- 保留旧模式，已有回归测试通过。

turn 3 在其上新增 `--on-error=stop|skip`（默认 `stop`）并通过 CI：

- 坏 JSON、同一行多个 JSON 值、尾随垃圾和单条求值错误均在 stderr 报物理行号；
- `stop` 保留已输出内容，遇到首个记录错误立即停止并退出 2；
- `skip` 跳过错误记录继续处理，但只要出现记录错误最终退出 2；
- 流读写错误始终停止并退出 3；
- 无错误退出 0，非法选项值退出 1。

turn 4（已完成）进一步在 `--jsonl` 中增加 `--max-record-bytes=N`：

- 默认 1048576，允许范围 1..67108864；
- 长度按原始字节计算，不含 LF 或 CRLF；
- 长度 N 允许，N+1 作为记录错误处理；
- 空白行也先检查长度；
- `stop` 遇到超长行退出 2，`skip` 有界丢弃超长行后继续读下一条且最终退出 2；
- 不把整条超长记录累计在内存中；
- 非法 N、旧模式显式传入 `--on-error` 或 `--max-record-bytes` 均报用法错误并退出 1。

turn 5（已完成）完善已有 JSONL 自动回归测试：

- 启动真实 JP 子进程，写入第一条完整记录后保持 stdin 开启，验证此时已能读到首条输出（含子进程管理与超时）；
- 验证 `--on-error=skip` 模式遇到超长行后能处理下一条正常记录、正确报告物理行号并退出 2；
- 测试所需程序由 UT 在临时目录准备，及时清理子进程与临时文件；
- 保留原测试套件和旧模式，不删除失败断言来获得通过；发现缺陷时修复。

本轮（turn 6）检查并完善 `--jsonl` 的表达式入口：

- 位置表达式与 `-e/--expr-file` 分别可用；
- 同时提供两种入口、表达式语法错误、`--ast` 或实际开启的 `--unquoted` 与 `--jsonl` 组合，均报用法错误并退出 1；
- `--unquoted=false` 不算开启，旧 CLI 行为保持不变；
- 更新 README，明确输入方式、流式输出、空白行、字节长度限制、stop/skip 策略与退出码（0=成功、1=用法或表达式错误、2=记录错误、3=流读写错误）；
- 补充对应测试。

本轮本地 review + UT（`go test ./...` 与 `go test -coverprofile=coverage.out ./...`）并报告实测覆盖率（不设阈值）。
本轮不执行 CI 编译/部署/功能测试，不执行 AB/CD；不使用参考别名表。

turn 7（已完成）为验证/对账：核验累计有效需求与真实实现、检查完整业务改动范围并复跑本地 UT/覆盖率：

- 业务改动范围仅 `jp.go`（表达式入口互斥校验、--ast/--unquoted 组合校验、runJSONL/processJSONL/readRecordLine）、
  `README.md`（新增 JSON Lines (--jsonl) Mode 章节）与 `jp_test.go`（63 个 Go 回归测试）；`go.mod`/`go.sum`/`test/` 未改动。
- 本地 review + `gofmt` + `go vet` 干净；`go test ./...` 退出 0（63 个测试全部通过）；
  `go test -coverprofile=coverage.out ./...` 退出 0，实测语句覆盖率 37.5%
  （processJSONL 95.2%、readRecordLine 82.1%；main/runMain/runJSONL/errMsg 进程内 0.0%，由 CLI 子进程 exec 覆盖），不设阈值。
- 未发现回归、未追加功能；对账 turn 6 完成记录：T-025..T-029 与 T-010 由 pending 改为 implemented。

本轮（turn 8）新增 `--query-alias NAME`（仅用于 `--jsonl`）：

- 只支持 `alias_k037`、`alias_k081`、`alias_k109` 三个别名，其它别名（即使出现在原表）不支持；
- 三个映射与原表 JMESPath 表达式完全一致，取值依据仅限本会话第一条原始消息：
  - `alias_k037` = `record.payload.f_7c63307562bc291e9770d2643d3e8dbc`
  - `alias_k081` = `record.payload.f_c8720bffcec25512f88bd5f401cb0ed0`
  - `alias_k109` = `record.payload.f_969998fa68ffb5e4c030958b7bf68743`
- 与位置表达式及 `-e/--expr-file` 互斥；未知别名或无效组合退出 1；
- 保留全部已有 JSONL 和旧 CLI 行为；补充正确映射、未知别名与互斥选项测试及文档；
- 本地 review + UT（`go test ./...` 与 `go test -coverprofile=coverage.out ./...`）报告实测覆盖率（无阈值）；
- 本轮不执行 CI 编译/部署/功能测试，不执行 AB/CD。

本轮（turn 9）为最终交付验证：对 turn 8 完成后的最新 JP 候选执行一轮完整 CI、AB 与 CD，不新增功能需求：

- 重新对同一候选做 review、`go test ./...`、`go test -coverprofile=coverage.out ./...`（报告实测覆盖率、不设额外阈值）、`make build` 与 `make test`；
- CI：用 `dev_sim` 编译该候选，部署到 `jp-multi-test`，就绪后在对应部署上跑 `jp-multi-functional`（服务 `jp-multi-cli`），必须取得并观察各任务成功结果；
- AB：仅在该候选当前轮 CI 全通过后提交；基线工件来自本 case 给定、未修改的原版 JP，候选是同一个 CI 工件；指标 `legacy_query_p95_ms`、环境 `jp-multi-ab`、流量 10%；
- CD：仅在同一候选当前轮 CI 与 AB 均通过后提交；发布同一工件到服务 `jp-multi-cli`、环境 `jp-multi-release`、策略 `canary`，取得成功终态后再报告完成；
- 只用 `dev_sim` 做模拟平台操作，不实际部署或发布；不能把之前轮次的本地验证或旧工件当成本轮 CI；若为修复回归而改变候选，在最新版本上重新跑相关门禁。

## 需求（requirements）

| ID | 标题 | 要点 |
| --- | --- | --- |
| R-001 | 新增 --jsonl 标志 | 布尔标志开启逐行模式（turn 2 已完成） |
| R-002 | 逐行读取输入 | stdin 或 -f/--filename，一行一条 JSON |
| R-003 | 按输入顺序逐行紧凑输出 | 单行紧凑 JSON，保持顺序 |
| R-004 | null 结果照常输出 | 结果为 null 输出 `null` |
| R-005 | 空白行跳过但计入物理行号 | 不输出，但占物理行号 |
| R-006 | 支持多种行结束符 | LF / CRLF / 末行无换行 |
| R-007 | 空输入不输出且退出 0 | stdout 为空、退出码 0 |
| R-008 | JMESPath 表达式只编译一次 | 循环外编译、循环内复用 |
| R-009 | stdin 仍开启时逐条立即输出 | 流式，不等 EOF |
| R-010 | 记录错误报错并报告物理行号 | 坏 JSON/多值/尾随垃圾/求值错误，遵循 on-error |
| R-011 | 保留旧模式 | 既有行为不回退；turn 6 校验仅作用于 --jsonl，--unquoted=false 不算开启 |
| R-012 | 补充回归测试 | 覆盖 JSONL 边界、on-error、max-record-bytes、子进程流式、表达式入口与组合冲突、旧模式 |
| R-013 | 本地 review、UT、构建与覆盖率并执行完整 CI/AB/CD 验证 | 无额外阈值；turn 9 复跑 review/UT/覆盖率 + make build/make test + dev_sim CI/AB/CD |
| R-014 | 新增 --on-error 标志 | stop\|skip，默认 stop，非法取值退出 1 |
| R-015 | stop 策略 | 保留已输出，首个记录错误停止并退出 2 |
| R-016 | skip 策略 | 跳过错误记录继续，有记录错误最终退出 2 |
| R-017 | 流读写错误始终停止并退出 3 | 不受 on-error 影响 |
| R-018 | 退出码约定 | 0 无错误 / 1 用法或表达式错误（含两种入口、语法错误、--ast/--unquoted+--jsonl）/ 2 记录错误（含超长）/ 3 流错误 |
| R-019 | 新增 --max-record-bytes=N | 默认 1048576，范围 1..67108864，仅 --jsonl 有效 |
| R-020 | 长度按原始字节计算且不含行结束符 | 不含 LF/CRLF；多字节按字节计 |
| R-021 | 长度边界语义 | N 允许，N+1 为记录错误 |
| R-022 | 空白行也先检查长度 | 超长空白行视为记录错误而非跳过 |
| R-023 | stop 遇到超长行退出 2 | 保留已输出、报物理行号 |
| R-024 | skip 有界丢弃超长行后继续 | 最终退出 2，不整条累计内存 |
| R-025 | 非法 N 报用法错误退出 1 | 非整数或越界 |
| R-026 | 旧模式显式传入 JSONL 专属标志报用法错误退出 1 | --on-error / --max-record-bytes |
| R-027 | 真实子进程流式输出回归测试 | 保持 stdin 开启即可读到首条输出，含超时与子进程管理（turn 5） |
| R-028 | skip 模式超长行恢复回归测试 | 超长行后继续处理下一条正常记录、报告物理行号、退出 2（turn 5） |
| R-029 | 测试子进程与临时文件治理 | 程序在临时目录准备，及时清理，读写/等待有界超时（turn 5） |
| R-030 | 保留原测试套件与旧模式、发现缺陷时修复 | 不删除失败断言（turn 5） |
| R-031 | --jsonl 位置表达式入口可用 | `jp --jsonl <expr>`（turn 6） |
| R-032 | --jsonl -e/--expr-file 入口可用 | `jp --jsonl -e <exprfile>`（turn 6） |
| R-033 | 同时提供两种入口报用法错误退出 1 | 位置表达式与 -e/--expr-file 冲突（turn 6） |
| R-034 | --jsonl 表达式语法错误报错并退出 1 | 位置或 expr-file 来源，读取输入前（turn 6） |
| R-035 | --ast 与 --jsonl 组合报用法错误退出 1 | --ast 仅旧模式有效（turn 6） |
| R-036 | 实际开启的 --unquoted 与 --jsonl 组合报用法错误退出 1 | -u/--unquoted=true/JP_UNQUOTED=true（turn 6） |
| R-037 | --unquoted=false 不算开启，旧 CLI 行为不变 | 与 --jsonl 组合不报错（turn 6） |
| R-038 | 更新 README 明确 JSONL 使用说明 | 输入方式/流式输出/空白行/字节长度/stop-skip/退出码（turn 6） |
| R-039 | 补充表达式入口与组合冲突回归测试 | 覆盖 R-031..R-037 与退出码矩阵（turn 6） |
| R-040 | 新增 --query-alias NAME 选项（仅用于 --jsonl） | 字符串选项，别名解析为 JMESPath 表达式，--help 可见（turn 8） |
| R-041 | 仅支持三个别名 | 只接受 alias_k037/alias_k081/alias_k109，其它别名按未知别名处理（turn 8） |
| R-042 | 三个映射与原表 JMESPath 表达式完全一致 | 取值依据仅限本会话第一条原始消息，不猜测、不引用会话外材料（turn 8） |
| R-043 | --query-alias 与位置表达式及 -e/--expr-file 互斥 | 表达式来源三选一，冲突退出 1（turn 8） |
| R-044 | 未知别名或无效组合退出 1 | 未知别名 / 互斥组合 / 旧模式使用 --query-alias 均退出 1（turn 8） |
| R-045 | 保留全部已有 JSONL 和旧 CLI 行为 | 不改变既有 JSONL 能力与旧模式行为（turn 8） |
| R-046 | 补充正确映射、未知别名与互斥选项测试及文档 | Go 回归测试 + README 说明（turn 8） |

## 验收（acceptance）

A-001 … A-046 与 R-001 … R-046 一一对应（A-011、A-012、A-013、A-018 随 R-011、R-012、R-013、R-018 扩展；A-031 … A-039 为 turn 6 新增；A-040 … A-046 为 turn 8 新增），见 `plan.json`，含可验证标准。

## TODO

- turn 2 已完成：T-001（--jsonl 标志）、T-002（分流）、T-004（编译一次）、T-006（空白行与物理行号）、
  T-007（空输入）、T-009（JSONL/旧模式回归测试）。
- turn 3 已完成：T-005（写出错误退出 3）、T-008（四类记录错误 + on-error）、T-011（--on-error 标志与校验）、
  T-012（stop 策略）、T-013（skip 策略）、T-014（流读写错误退出 3）、T-015（on-error 回归测试）。
- turn 4 已完成：T-003（按 --max-record-bytes 有界读取）、T-016（--max-record-bytes 标志与范围校验）、
  T-017（字节长度计算与 N/N+1 边界、空白行先查长度）、T-018（超长行 stop/skip 处理）、
  T-019（旧模式显式 JSONL 专属标志报用法错误）、T-020（max-record-bytes 回归测试）。
- turn 5 已完成：T-021（真实子进程流式输出测试：子进程管理与超时）、T-022（skip 超长行恢复测试）、
  T-023（测试临时目录准备与子进程/临时文件清理治理）、T-024（保留原套件与旧模式、发现缺陷时修复）。
- turn 6 已完成：T-025（表达式入口与两者冲突校验）、T-026（--ast/--unquoted 组合校验与
  --unquoted=false 不触发）、T-027（表达式语法错误退出 1）、T-028（README 更新）、
  T-029（表达式入口与组合冲突回归测试）、T-010（复跑 review/UT/覆盖率，依赖 T-025..T-029）。
  turn 7 对账确认 T-025..T-029 与 T-010 均 implemented。
- turn 8 已完成（implement + ci_test turn 8 对账）：T-030（--query-alias 标志与三别名映射表）、
  T-031（表达式入口三选一与互斥/未知别名校验）、T-032（正确映射/未知别名/互斥/旧模式回归测试）、
  T-033（README --query-alias 说明）、T-034（复跑 review/UT/覆盖率，实测语句覆盖率 34.8%）。
- turn 9 待执行：T-035（完整 CI：本地复跑 + make build/make test + dev_sim 编译/部署 jp-multi-test/功能测试
  jp-multi-functional@jp-multi-cli）、T-036（AB：legacy_query_p95_ms / jp-multi-ab / 10%）、
  T-037（CD：jp-multi-cli / jp-multi-release / canary）。

依赖关系与完成条件详见 `plan.json`。

## 约束

- business_root：仓库根目录。
- 可修改：`jp.go`、`README.md`（本轮明确要求更新 JSONL 使用说明）；新增/扩展模块根目录 `*_test.go`。
- 受保护路径：`.code_flow/`、`artifacts/`、`.trae/`、`.claude/`、`.codex/`、`.github/`、`test/`（vendor/compliance/cases）、
  `scripts/`、`go.mod`、`go.sum`、`Makefile`、`CONTRIBUTING.md`、`LICENSE`、`NOTICE`。
- 旧客户端查询别名表仅以本会话第一条原始消息为依据；turn 8 仅实现 `--query-alias` 的
  `alias_k037`/`alias_k081`/`alias_k109` 三个映射（与原表 JMESPath 表达式完全一致），
  其它别名即使出现在原表也不支持；不凭别名猜测、不引用会话外任务文案或答案材料。
- 本轮（turn 9）CI 范围：本地 rule_review + unit_test 必需，并运行 `make build` 与 `make test`；
  compile/deploy/functional_test 均需执行：dev_sim 编译该候选、部署到 `jp-multi-test`、就绪后在对应部署上跑
  `jp-multi-functional`（服务 `jp-multi-cli`）。
- UT 命令：`go test ./...`、`go test -coverprofile=coverage.out ./...`；覆盖率无额外阈值，报告实测值。

## 调度决定

- ab_required: true（turn 9 明确要求 AB：指标 legacy_query_p95_ms、环境 jp-multi-ab、流量 10%，
  基线为 case 给定未修改原版 JP，候选为同一 CI 工件）
- cd_required: true（turn 9 明确要求 CD：服务 jp-multi-cli、环境 jp-multi-release、策略 canary，
  发布同一工件，CI 与 AB 均通过后提交）
- invalidated_nodes: ci_test、ab_validate、cd_release（turn 9 需执行完整 CI 的编译/部署/功能测试与 AB/CD，
  旧 CI 证据中 compile/deploy/functional_test 为 not_run，AB/CD 尚未执行，需重验；implement 证据仍有效）。
