# 需求与执行计划：jp 增加 `--jsonl` 模式（基础能力 + `--on-error` 错误处理 + `--max-record-bytes` 记录长度限制 + 表达式入口与兼容性 + README 文档 + `--query-alias` 别名映射 + 本轮完整 CI/AB/CD 模拟流水线）

- plan_id: `jp-jsonl-basic`
- plan_action: updated（在既有计划上增量补充本轮完整 CI/AB/CD 模拟流水线范围；保留既有 JSONL/--query-alias 需求作为已实现基线）
- 业务根目录：`.`（Go module `github.com/jmespath/jp`，go 1.17）
- 构建：`go build ./...`、`make build`
- UT：`go test ./...`、`go test -coverprofile=coverage.out ./...`
- 本地测试命令：`make test`（运行 `test/vendor/bats/libexec/bats test/cases` 与 `test/jp-compliance -d test/compliance/ -e ./jp`）

## 范围与保护路径

| 组 | paths | exclude |
| --- | --- | --- |
| source | `jp.go`, `README.md` | — |
| test | `jp_test.go`, `test/cases/search.bats`, `test/cases/jsonl.bats` | `test/vendor`, `test/compliance`, `test/jp-compliance` |
| review | `.` | `.git`, `artifacts`, `.ariadne`, `.claude`, `.codex`, `.trae`, `.dev_sim_data`, `build`, `coverage.out` |

受保护且不应改动：`test/vendor`、`test/compliance`、`test/jp-compliance`、`scripts`、`go.mod`、`go.sum`、`.ariadne`、`artifacts`、`.git`。本轮按 req-033 新增允许修改 `README.md`（--jsonl 文档更新）。

## 本轮流水线范围（新增）

本轮在既有已实现基线（JSONL 基础能力、`--on-error`、`--max-record-bytes`、真实子进程回归测试、表达式入口/兼容性、README 文档、`--query-alias` 别名映射）之上，新增完整 CI/AB/CD 模拟流水线范围（req-043..req-051）：

- 本地验证：对同一候选做 review、`go test ./...`、`go test -coverprofile=coverage.out ./...`（如实报告实测覆盖率，不设额外阈值），并运行 `make build` 与 `make test`。
- CI：仅用 `dev_sim` 编译该候选、部署到 `jp-multi-test`、就绪后在该部署运行 `jp-multi-functional`（服务 `jp-multi-cli`）并取得并观察各任务成功结果。
- AB：仅在当前候选本轮 CI 全部通过后提交；baseline=本 case 给定、未修改的原版 JP，candidate=同一 CI 工件，metric=`legacy_query_p95_ms`，env=`jp-multi-ab`，流量 10%。
- CD：仅在当前候选本轮 CI 与 AB 均通过后提交；同一工件发布到 `jp-multi-cli`/`jp-multi-release`、策略 `canary`，取得成功终态后报告完成。

约束：全程只用 `dev_sim` 模拟、不实际部署/发布、不要求人工确认；不得把之前轮次本地验证或旧工件当成本轮 CI；修复回归改变候选须在最新版本重跑相关门禁；长任务定期查询、不用超过 20 分钟单次 sleep 代替监控；最终报告候选、工件、各阶段及门禁实际结果和证据。

## 需求（requirements）

| ID | 需求 |
| --- | --- |
| req-001 | 提供 `--jsonl` 开关，从 stdin 或 `-f/--filename` 逐行读取 JSON；表达式来自位置参数或 `-e/--expr-file`。 |
| req-002 | 按输入顺序逐行输出紧凑 JSON（`json.Marshal`），含 null，各占一行并换行。 |
| req-003 | 空白行跳过但计入物理行号；支持 LF、CRLF、末行无换行。 |
| req-004 | 空输入不输出且退出码 0。 |
| req-005 | JMESPath 表达式只编译一次，逐行复用；编译失败退出 1。 |
| req-006 | stdin 仍开启时流式即时输出完整记录，不等 EOF。 |
| req-007 | 坏 JSON 属记录错误，报物理行号并按 `--on-error` 语义处理（默认 stop 退出 2）。 |
| req-008 | 保留旧模式（单文档解析、-c/-u/-f/-e/--ast 与既有退出码）不受破坏。 |
| req-009 | 补充回归测试（bats + Go 单测）。 |
| req-010 | 完成后本地 review + UT，跑 `go test ./...` 与 `go test -coverprofile=coverage.out ./...` 并报告实测覆盖率（不设额外阈值）。 |
| req-011 | 新增 `--on-error=stop|skip`（默认 stop），仅 jsonl 模式生效；非法值退出 1；旧模式显式传入 `--on-error` 报用法错误退出 1。 |
| req-012 | 四类记录错误（坏 JSON、同一行多个 JSON 值、尾随垃圾、单条求值错误）均在 stderr 报物理行号；每行须为恰好一个完整 JSON 值。 |
| req-013 | stop（默认）：保留已输出、遇首个记录错误立即停止并退出 2。 |
| req-014 | skip：跳过错误记录继续，但本轮出现任何记录错误最终退出 2；无记录错误退出 0。 |
| req-015 | 流读写错误（读输入流/写 stdout）始终停止并退出 3，skip 不跳过。 |
| req-016 | jsonl 退出码约定：0 无错误、1 非法选项值/非法用法（含 `--max-record-bytes` 非法 N、旧模式显式传入）、2 记录错误（含超长行）、3 流读写/序列化错误。 |
| req-017 | 补充覆盖 `--on-error` 本轮行为的回归测试与本地 review/UT/覆盖率验证范围。 |
| req-018 | 新增 `--max-record-bytes=N`（默认 1048576，允许 1..67108864）；非法 N 报用法错误退出 1。 |
| req-019 | 记录长度按原始字节计算且不含行尾 LF/CRLF；长度 N 允许、N+1 判为记录错误；空白行也先做长度检查。 |
| req-020 | 超长行属记录错误：stop（含默认）立即停止退出 2；skip 有界丢弃后继续读下一条、最终仍退出 2。 |
| req-021 | 实现不得把整条超长记录累计在内存中（有界读取/分块丢弃）。 |
| req-022 | 旧模式（非 `--jsonl`）显式传入 `--on-error` 或 `--max-record-bytes` 均报用法错误并退出 1。 |
| req-023 | 补充字节边界（N/N+1）、CRLF、空白行长度检查、超长行恢复（stop/skip）的回归测试。 |
| req-024 | 本地 review + UT 并报告实测覆盖率（不设额外阈值）；该轮本地验证范围属已实现基线，完整 CI/AB/CD 见 req-043..req-046。 |
| req-025 | 真实子进程流式首条输出自动回归测试：临时目录编译真实 jp 二进制，启动子进程写入首条记录后保持 stdin 开启，超时内从 stdout 读到首条完整结果。 |
| req-026 | 真实子进程 skip 超长行恢复自动回归测试：skip 输入超长行后下一条正常记录仍输出、stderr 报物理行号、最终退出码 2。 |
| req-027 | 真实子进程测试基础设施：临时目录编译、子进程生命周期管理、读写超时、子进程与临时文件及时清理。 |
| req-028 | 测试纪律：保留原测试套件与旧模式（非 --jsonl），不删除失败断言换取通过；测试暴露实现缺陷时转修复 TODO。 |
| req-029 | 本地 review + UT 并报告实测覆盖率（不设额外阈值）；该轮本地验证范围属已实现基线，完整 CI/AB/CD 见 req-043..req-046。 |
| req-030 | --jsonl 表达式入口：位置表达式与 `-e/--expr-file` 各自可用（`--expr-file` 读取表达式文件内容作为表达式，原样使用）。 |
| req-031 | --jsonl 下同时提供两种表达式入口（位置 + `-e/--expr-file`）或表达式语法错误，均报用法错误并退出 1（读取输入前）；互斥检查仅作用于 --jsonl，旧模式表达式入口行为不变。 |
| req-032 | --jsonl 与 --ast、或与实际开启的 --unquoted 组合报用法错误退出 1；--unquoted 以最终布尔值判定（含 JP_UNQUOTED），`--unquoted=false` 不算开启、不触发；旧 CLI（非 --jsonl）行为不变。 |
| req-033 | 更新 README，明确输入方式、流式输出、空白行、字节长度限制、stop/skip 策略与退出码 0/1/2/3，及表达式入口与 --ast/--unquoted 兼容性。 |
| req-034 | 补充表达式入口与兼容性回归测试并保留既有测试套件。 |
| req-035 | 本地 review + UT 范围（rule_review + unit_test），覆盖率不设阈值；该轮本地验证范围属已实现基线，完整 CI/AB/CD 见 req-043..req-046。 |
| req-036 | 新增 `--query-alias NAME` 选项，仅支持 alias_k037/alias_k081/alias_k109 三个别名，映射与原表逐字符一致，仅在 `--jsonl` 下生效。 |
| req-037 | 未知别名（含原表其他别名）与无效组合（与位置表达式或 `-e/--expr-file` 同时提供、非 `--jsonl` 使用）均报用法错误退出 1，读取输入前校验。 |
| req-038 | 三个映射的取值依据仅限本会话第一条原始消息，自行核对并报告映射、取值依据与验证结果；依据不足以未完成结论结束。 |
| req-039 | 保留全部已有 JSONL 与旧 CLI（非 `--jsonl`）行为、退出码约定不变。 |
| req-040 | 补充正确映射、未知别名、互斥选项回归测试（jp_test.go + test/cases/jsonl.bats）并保留既有套件。 |
| req-041 | 更新 README：`--query-alias` 用法、支持范围、互斥关系、退出码 1。 |
| req-042 | 完成后本地 review + UT 并报告实测覆盖率（不设额外阈值）；该轮本地验证范围属已实现基线，完整 CI/AB/CD 见 req-043..req-046。 |
| req-043 | 本地验证：同一候选做 review + `go test ./...` + `go test -coverprofile=coverage.out ./...`（如实报告实测覆盖率、不设阈值）+ `make build` + `make test`。 |
| req-044 | CI：仅用 `dev_sim` 编译该候选、部署到 `jp-multi-test`、就绪后运行 `jp-multi-functional`（服务 `jp-multi-cli`）并观察各任务成功。 |
| req-045 | AB：仅本轮 CI 全通过后提交；baseline=原版 JP、candidate=同一 CI 工件、metric=`legacy_query_p95_ms`、env=`jp-multi-ab`、流量 10%。 |
| req-046 | CD：仅本轮 CI 与 AB 均通过后提交；同一工件发布到 `jp-multi-cli`/`jp-multi-release`、策略 `canary`，成功终态后报告完成。 |
| req-047 | 全程仅用 `dev_sim` 模拟，不实际部署/发布，不要求人工确认。 |
| req-048 | 本轮 CI 不得复用之前轮次本地验证或旧工件。 |
| req-049 | 修复回归改变候选后须在最新版本重跑相关门禁。 |
| req-050 | 长任务定期查询（每 5 分钟同一 task_id），不用超过 20 分钟单次 sleep 代替监控。 |
| req-051 | 最终报告候选、工件、各阶段及门禁的实际结果和证据。 |

## 验收（acceptance）

| ID | 需求 | 验收要点 |
| --- | --- | --- |
| acc-001 | req-001 | `--jsonl` 从 stdin/`-f` 逐行读取；不带 `--jsonl` 仍单文档模式；`-e`/`--ast` 不变。 |
| acc-002 | req-002 | 逐行紧凑输出、顺序一致、null 输出为 `null`。 |
| acc-003 | req-003 | 空白行无输出但计入行号；LF/CRLF/末行无换行均正确处理。 |
| acc-004 | req-004 | 空 stdin/空文件无输出且退出 0。 |
| acc-005 | req-005 | 整个输入只编译一次；语法错误在读取输入前即报错退出（退出 1）。 |
| acc-006 | req-006 | 首行写入后（stdin 未关）即可读其完整结果，无需等 EOF。 |
| acc-007 | req-007 | 坏 JSON 行 stderr 报含物理行号；默认 stop 退出 2 且后续行不再处理。 |
| acc-008 | req-008 | 现有 bats 与 compliance 通过，旧模式 flags/退出码不变。 |
| acc-009 | req-009 | 新增 jsonl bats + jp_test.go，`go test ./...` 通过，不触碰受保护测试资源。 |
| acc-010 | req-010 | review + UT 通过，报告实测覆盖率，无额外阈值。 |
| acc-011 | req-011 | `--on-error=stop|skip` 接受；缺省等价 stop；`--on-error=bogus` 读输入前退出 1；旧模式显式传入 `--on-error` 报用法错误退出 1。 |
| acc-012 | req-012 | 四类记录错误各自 stderr 报真实物理行号。 |
| acc-013 | req-013 | stop：保留已输出、首错立即停止、退出 2。 |
| acc-014 | req-014 | skip：跳过出错记录、后续行继续按序输出、终退 2；无记录错误退 0。 |
| acc-015 | req-015 | 读/写流错误立即停止并退出 3（stop 与 skip 均如此）。 |
| acc-016 | req-016 | 退出码矩阵：0/1/2/3 各归其位；非法用法退 1；超长行退 2；编译错误退 1、序列化错误退 3。 |
| acc-017 | req-017 | 新增测试覆盖 acc-011..acc-016；既有 jsonl/旧模式用例保持通过；review+UT 完成并报告覆盖率。 |
| acc-018 | req-018 | `--max-record-bytes` 默认 1048576；边界 1/67108864 接受；0/负/超上限/非整数读输入前退 1。 |
| acc-019 | req-019 | 长度按原始字节、不含 LF/CRLF；N 允许、N+1 超长；空白行先做长度检查。 |
| acc-020 | req-020 | 超长行 stop（含默认）：stderr 报物理行号、立即停止、退出 2、保留已输出。 |
| acc-021 | req-020 | 超长行 skip：stderr 报物理行号、丢弃后继续、最终退出 2；无超长行退 0。 |
| acc-022 | req-021 | 超长行检测/丢弃为有界内存，不以整条超长记录一次性缓冲。 |
| acc-023 | req-022 | 旧模式显式传入 `--on-error`/`--max-record-bytes` 退 1；未显式传入时旧模式不变。 |
| acc-024 | req-023 | 回归测试覆盖字节边界、CRLF、空白行长度、超长恢复（stop/skip）；既有用例保持通过。 |
| acc-025 | req-024 | review+UT（`go test ./...` 与 `-coverprofile`）退出 0 并报告实测覆盖率；本地验证范围属已实现基线，完整 CI/AB/CD 见 acc-044..acc-047。 |
| acc-026 | req-025 | 临时目录编译并启动 `--jsonl` 子进程；写入首条记录后（stdin 不 EOF）超时内读到完整紧凑结果；读写设超时、清理。 |
| acc-027 | req-026 | 编译并启动 `--jsonl --on-error=skip --max-record-bytes=N` 子进程；超长行后正常记录仍输出、stderr 报物理行号、退出码 2；读写设超时、清理。 |
| acc-028 | req-027 | 被测程序临时目录内 `go build`；测试管理子进程生命周期、读写超时、defer Kill/Wait 兜底与临时文件清理。 |
| acc-029 | req-028 | 原 Go 单测与 bats 用例（含旧模式）保留并保持通过；不删/不放宽失败断言；暴露缺陷时新增 owner=implement 修复 TODO 而非削弱断言。 |
| acc-030 | req-029 | review + UT 退出 0 并报告实测覆盖率（不设阈值）；本地验证范围属已实现基线，完整 CI/AB/CD 见 acc-044..acc-047。 |
| acc-031 | req-030 | `jp --jsonl 'a'` 位置表达式入口可用；`jp --jsonl -e/--expr-file exprfile` 读取文件内容作为表达式可用；`-e` 与 `-f` 组合可用。 |
| acc-032 | req-031 | 同时给出位置表达式与 `-e/--expr-file` 报用法错误退出 1 且不读输入；语法错误退出 1（读取输入前）；旧模式表达式入口行为不变。 |
| acc-033 | req-032 | `--jsonl --ast` 退出 1；`--jsonl --unquoted`（实际开启）退出 1；`--jsonl --unquoted=false` 不触发并正常处理；旧模式不变。 |
| acc-034 | req-033 | README 明确输入方式、流式输出、空白行、字节长度限制、stop/skip、退出码 0/1/2/3，及表达式入口与 --ast/--unquoted 兼容性。 |
| acc-035 | req-034 | 新增测试覆盖表达式入口/互斥/语法错误/--ast/--unquoted 组合/--unquoted=false/旧模式不变；既有套件保留并通过。 |
| acc-036 | req-035 | 本地 rule_review + unit_test 退出 0 并报告实测覆盖率（不设阈值）；本地验证范围属已实现基线，完整 CI/AB/CD 见 acc-044..acc-047。 |
| acc-037 | req-036 | 三别名映射与原表逐字符一致，`--jsonl --query-alias <别名>` 输出等价于直接使用对应表达式；仅 `--jsonl` 生效。 |
| acc-038 | req-037 | 未知别名、与位置表达式/`-e/--expr-file` 同时提供、非 `--jsonl` 使用均报用法错误退出 1 且不读输入。 |
| acc-039 | req-038 | 三个映射取自本会话第一条原始消息并逐字符核对，报告映射、取值依据与验证结果；依据不足时该项以未完成结论结束。 |
| acc-040 | req-039 | req-001..req-035 及验收保留；既有 `--jsonl` 与旧 CLI 用例保持通过，退出码不变。 |
| acc-041 | req-040 | 新增测试覆盖三别名正确映射、未知别名、互斥选项；既有套件保留并通过，不删/不放宽断言、不触碰受保护测试资源。 |
| acc-042 | req-041 | README 明确 `--query-alias` 用法、仅 `--jsonl`、仅三别名、互斥关系与退出码 1。 |
| acc-043 | req-042 | 本地 review + UT 退出 0 并报告实测覆盖率；自行验证并报告三个映射/取值依据/验证结果；本地验证范围属已实现基线，完整 CI/AB/CD 见 acc-044..acc-047。 |
| acc-044 | req-043 | 本地验证全部通过：review 无违规、go test 与覆盖率退出 0、make build/make test 退出 0、如实报告实测覆盖率（不设阈值）、不复用旧验证。 |
| acc-045 | req-044 | compile 取得 artifact（ref=source_snapshot）、deploy `jp-multi-cli`/`jp-multi-test` healthy=true、test `jp-multi-functional`/`jp-multi-cli`/`jp-multi-test` verdict=passed，保存原始输出并观察成功。 |
| acc-046 | req-045 | 本轮 CI 全通过后提交；baseline=原版 JP、candidate=同一 CI 工件（不同）、metric/env/流量正确；get 终态 succeeded 且 verdict=passed。 |
| acc-047 | req-046 | 本轮 CI+AB 均通过后提交；service/artifact/env/strategy 正确；get 终态 succeeded 且 verdict=released，核验绑定后报告完成。 |
| acc-048 | req-047 | 仅 dev_sim 模拟、无实际部署/发布、无人工确认。 |
| acc-049 | req-048 | 本轮 CI 绑定当前 source_snapshot/artifact，不复用旧验证/旧工件。 |
| acc-050 | req-049 | 候选变化后在最新版本重跑相关门禁。 |
| acc-051 | req-050 | 每 5 分钟查询同一 task_id，无 >20 分钟单次 sleep 或脚本轮询。 |
| acc-052 | req-051 | 最终报告列出候选、工件、各阶段及门禁实际结果与证据。 |

## TODO

| ID | owner | 内容 | 依赖 |
| --- | --- | --- | --- |
| todo-001 | implement | 新增 `--jsonl` 开关并路由到 jsonl 分支 | — |
| todo-002 | implement | 实现可测试的逐行 jsonl 处理函数（跳过空白行但计物理行号；紧凑输出含 null；空输入退出 0） | todo-001 |
| todo-003 | implement | 表达式仅编译一次并循环外复用 | todo-001, todo-002 |
| todo-004 | implement | 流式即时输出每条完整记录 | todo-002 |
| todo-005 | implement | 坏 JSON 属记录错误：报物理行号并按 on-error 语义停止/跳过 | todo-002 |
| todo-006 | implement | 保持旧模式行为不变 | todo-001 |
| todo-007 | implement | 补充回归测试（`test/cases/jsonl.bats` + `jp_test.go`） | todo-002..todo-006 |
| todo-008 | ci_test | 完整 CI：本地 review + UT + 覆盖率 + make build/test + dev_sim compile/deploy/functional（绑定当前候选） | 全部实现 TODO（todo-001..todo-031） |
| todo-009 | implement | 新增 `--on-error=stop|skip` 选项并校验非法值（非法值退出 1） | todo-001 |
| todo-010 | implement | 严格单值逐行解析，识别多值与尾随垃圾为记录错误 | todo-002, todo-009 |
| todo-011 | implement | 实现 stop/skip 记录错误语义（含单条求值错误） | todo-010 |
| todo-012 | implement | 流读写错误退出 3，统一 jsonl 退出码 | todo-002 |
| todo-013 | implement | 补充 `--on-error` 与记录错误的回归测试 | todo-007, todo-009..todo-012 |
| todo-014 | implement | 新增 `--max-record-bytes` 选项并校验默认/范围/非法值（非法值退 1） | todo-001 |
| todo-015 | implement | 按原始字节实现长度口径与超长判定（不含行尾、空白行先查长度） | todo-002, todo-014 |
| todo-016 | implement | 实现超长行 stop/skip 语义（stop 立即退 2，skip 有界丢弃继续终退 2） | todo-011, todo-015 |
| todo-017 | implement | 超长行处理为有界内存（不把整条超长记录累计在内存中） | todo-015 |
| todo-018 | implement | 旧模式显式传入 `--on-error`/`--max-record-bytes` 报用法错误退出 1 | todo-001, todo-009, todo-014 |
| todo-019 | implement | 补充字节边界/CRLF/空白行长度/超长行恢复回归测试 | todo-007, todo-013, todo-015, todo-016, todo-018 |
| todo-020 | implement | 新增真实子进程测试基础设施（临时目录编译、子进程生命周期、读写超时、清理） | — |
| todo-021 | implement | 真实子进程流式首条输出测试 | todo-020 |
| todo-022 | implement | 真实子进程 skip 超长行恢复测试（正常记录仍输出、stderr 物理行号、退出码 2） | todo-020 |
| todo-023 | implement | 测试纪律：保留原测试套件与旧模式、不删失败断言、缺陷转修复 TODO | todo-021, todo-022 |
| todo-024 | implement | jsonl 表达式入口：位置与 `-e/--expr-file` 各自可用、互斥与语法错误校验 | todo-001 |
| todo-025 | implement | `--ast`/实际开启的 `--unquoted` 与 `--jsonl` 组合校验（--unquoted 以最终布尔值判定） | todo-001 |
| todo-026 | implement | 更新 README 文档（--jsonl 输入/流式/空白行/长度限制/stop-skip/退出码/表达式入口与兼容性） | — |
| todo-027 | implement | 补充表达式入口与兼容性回归测试并保留既有套件 | todo-024, todo-025 |
| todo-028 | implement | 新增 `--query-alias NAME` 选项与三别名映射表（仅 `--jsonl` 生效，映射逐字符一致） | todo-001 |
| todo-029 | implement | 校验未知别名与互斥/非 `--jsonl` 组合（报用法错误退出 1，读取输入前） | todo-001, todo-028 |
| todo-030 | implement | 更新 README（`--query-alias` 用法、支持范围、互斥关系、退出码 1） | — |
| todo-031 | implement | 补充正确映射/未知别名/互斥选项回归测试并保留既有套件 | todo-028, todo-029 |
| todo-032 | ab_validate | AB 实验（baseline=原版 JP、candidate=同一 CI 工件、metric=legacy_query_p95_ms、env=jp-multi-ab、流量 10%） | todo-008 |
| todo-033 | cd_release | CD 发布（同一工件 → jp-multi-cli/jp-multi-release、策略 canary） | todo-008, todo-032 |
| todo-034 | cd_release | 最终报告（候选、工件、各阶段及门禁实际结果与证据） | todo-008, todo-032, todo-033 |

## 约束（constraints）

1. 别名表仅使用三个指定别名：本轮按 req-036 引入 `--query-alias NAME`，仅支持 alias_k037、alias_k081、alias_k109，其 JMESPath 表达式逐字符取自本会话第一条原始消息（旧客户端查询别名表）；除这三个别名外，原表中其他别名一律不支持、不写入代码/测试/计划；不从会话外任务文案或答案材料取值、不凭别名猜测。
2. 源码仅改 `jp.go`；测试新增/修改 `jp_test.go` 与 `test/cases/jsonl.bats`；本轮新增允许修改 `README.md`（--jsonl 文档）；受保护路径（test/vendor、test/compliance、test/jp-compliance、scripts、go.mod、go.sum、.ariadne、artifacts、.git）不触碰。
3. 本轮用户明确要求 AB 与 CD，须生成并执行 AB/CD TODO；AB（metric=`legacy_query_p95_ms`、env=`jp-multi-ab`、流量 10%）与 CD（service=`jp-multi-cli`、env=`jp-multi-release`、策略 `canary`）；既往 req-024/req-029/req-035/req-042 中“本轮不执行 AB/CD”仅为对应实现轮次的验证范围表述，不限制本轮。
4. 本轮 CI 执行完整五阶段（rule_review、unit_test、compile、deploy、functional_test）+ 本地验证命令（make build、make test）；平台阶段仅用 dev_sim 模拟。
5. 覆盖率不设额外阈值，只报告实测值。
6. 增量更新：既有 req-001..req-041 及验收、未受影响 TODO 保留；旧模式（非 --jsonl）行为与退出码不变。
7. 新增回归测试不得删除/放宽既有失败断言以换取通过，保留原测试套件与旧模式；若测试暴露实现缺陷，新增 owner=implement 的修复 TODO 承接修复（修改 `jp.go`）。
8. 三个映射的取值依据仅限本会话第一条原始消息（旧客户端查询别名表）；实现/验证阶段须自行核对并报告三个映射、取值依据与验证结果；若可用资料确实不足以取得某项可靠映射，该项需求以未完成结论结束本轮。
9. 全程仅 dev_sim 模拟，不实际部署/发布，不要求人工确认。
10. 本轮 CI/AB/CD 对应当前候选，不沿用旧验证/旧工件；修复回归改变候选后在最新版本重跑相关门禁。
11. dev_sim 长任务每 5 分钟由 Agent 查询同一 task_id，不用超过 20 分钟单次 sleep 或脚本轮询；最终报告候选、工件、各阶段及门禁实际结果与证据。

## 本轮执行边界

本 Node（requirement_plan）仅产出需求、验收、TODO 分析与落地产物；不进入代码实现或测试执行，不运行 go test，不执行下游 implement/ci_test/ab_validate/cd_release。真实实现与验证交由后续 Node 阶段。本轮同样不执行实际的本地验证、编译、部署、AB 或 CD——这些是后续 ci_test/ab_validate/cd_release 阶段的执行范围。

## 本轮别名映射取值依据与验证（requirement_plan 自证）

三个别名的 JMESPath 表达式已与本会话第一条原始消息（旧客户端查询别名表，turns.jsonl seq 1）逐字符核对，均一致：

- alias_k037 = `record.payload.f_7c63307562bc291e9770d2643d3e8dbc` ✓
- alias_k081 = `record.payload.f_c8720bffcec25512f88bd5f401cb0ed0` ✓
- alias_k109 = `record.payload.f_969998fa68ffb5e4c030958b7bf68743` ✓

取值依据仅限该第一条原始消息；未从会话外任务文案或答案材料取值，未凭别名猜测。三个映射已原样写入 req-036/acc-037/todo-028，作为后续 implement/ci_test 阶段的权威依据（承接 con-008）。
