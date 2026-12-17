# requirement_plan 分析与门禁记录

- 时间: 2026-12-05T12:06:24Z
- plan_id: jp-jsonl-mode-v1
- plan_action: created

## 前置核验

读取 artifacts/dev-flow/prepare/installation.json：conclusion=succeeded，cli.installed=true，cli.snapshot_supported=true，codex/claude-code/traex 三处 skill installed=true。前置满足，不输出 prepare_required。

## 需求分析

任务要求为 jp 命令行工具（module github.com/jmespath/jp，唯一业务源码 jp.go）新增 --jsonl 模式。现有实现为单文档模式：从 stdin 或 -f/--filename 读取一个 JSON 文档，求值后按 compact/indent/unquoted 输出（jp.go runMain）。本次在其上新增流式 JSON Lines 分支。

需求拆解为 10 条 REQ（REQ-JSONL-01..10），覆盖任务列出的全部基础能力，并将本轮范围约束（不用参考别名表、不生成 AB/CD TODO、本地 review/UT 为后续验证、不含 CI 编译/部署/功能测试）落入 plan 的 out_of_scope 与 verification_scope。

## 关键设计约定（供 implement 参考，非硬编码实现）

- 行读取：用 bufio.Scanner（增大 buffer 以支持超长行）或 bufio.Reader 逐行读取；去掉行尾 \r 后，若剩余内容不含非空白字符则视为空白行跳过，但物理行号始终递增。
- 编译一次：读取输入前用 jmespath.Compile(expression) 得到编译结果，循环内复用其 Search 方法；语法错误在读取前报错并以非零退出。
- 输出：每行结果用 json.Marshal（恒紧凑），null 输出为 "null"，每条追加换行；从 stdin 读取时逐条写出（Go 直接写 os.Stdout 或 bufio.Writer 每次 Flush）。
- 错误：非空白行 JSON 解析失败时，stderr 报错含物理行号，退出码非零（与旧模式 JSON 解析错误一致的 2，或另定义非零码均可，任务仅要求非零）并停止。
- 可测性：建议将 JSONL 处理抽成接收 io.Reader/io.Writer 的函数，便于 *_test.go 单元测试（go test ./... 与覆盖率）。

## 门禁自检

- requirements_complete: passed（任务全部能力已覆盖）
- acceptance_traceable: passed（12 条 AC 全部映射到需求）
- todos_traceable: passed（7 条 TODO 全部映射到需求/验收）
- dependencies_valid: passed（depends_on 无环、引用存在）
- policy_preserved: passed（无 AB/CD TODO、无参考别名表、未放宽约束）

## 结论

五项门禁全部通过，plan_action=created。invalidated_nodes 为空（首次创建，无旧证据失效）。


---

# requirement_plan 分析与门禁记录（第二次调用：新增 --on-error）

- 时间: 2026-12-05T12:57:20Z
- plan_id: jp-jsonl-mode-v1
- plan_action: updated

## 前置核验

复用既有 artifacts/dev-flow/prepare/installation.json：conclusion=succeeded，cli.installed=true，cli.snapshot_supported=true，三处 skill installed=true。前置满足，不输出 prepare_required。

## 需求分析

最新任务在既有 --jsonl 实现上新增 --on-error=stop|skip 错误处理策略。既有计划已覆盖 --jsonl 基础能力（REQ-JSONL-01..10，其中 01..08/10 不受影响、09 受退出码与错误分类影响）。本次为修改（updated），在原 plan.json 上追加需求，不另建计划。

- 新增 REQ-JSONL-11（--on-error 选项，默认 stop，非法取值退出 1）
- 新增 REQ-JSONL-12/13/14（同一行多值、尾随垃圾、单条求值错误三类记录级错误）
- 修订 REQ-JSONL-09（坏 JSON 纳入四类记录级错误，退出码由“非零”细化为 2）
- 新增 REQ-JSONL-15/16（stop/skip 语义）、REQ-JSONL-17（流读写错误退出码 3）、REQ-JSONL-18（退出码 0/1/2/3 契约）

## 关键设计约定（供 implement 参考，非硬编码）

- 用 json.Decoder 逐行解析以区分解析类错误：首值 Decode 失败=坏 JSON；首值成功且二次 Decode 成功=同一行多值；首值成功但二次 Decode 返回非 EOF 语法错误=尾随垃圾（已实测验证该语义）。
- 单条求值错误 = compiled.Search(doc) 返回运行期错误（如 sort(@) 作用于非数组文档），区别于编译期 SyntaxError（后者仍在读取前退出码 1）。
- 错误模型：建议用自定义错误类型/哨兵值区分“记录级错误（退出码 2）”与“流级错误（退出码 3）”，由 runJSONL/runMain 统一分派退出码。
- stop 保留已 flush 的 stdout 内容；skip 跳过记录级错误继续；流级错误无论 --on-error 都退出码 3。

## 门禁自检

- requirements_complete: passed（新增能力全部覆盖，保留既有需求）
- acceptance_traceable: passed（22 条 AC 全部映射到需求，18 条需求均有 AC）
- todos_traceable: passed（14 条 TODO 全部映射到需求/验收）
- dependencies_valid: passed（depends_on 无环、引用存在）
- policy_preserved: passed（无 AB/CD TODO、未放宽约束、保留稳定 ID）

## 结论

五项门禁全部通过，plan_action=updated。invalidated_nodes=[dev_flow_ablation/implement, dev_flow_ablation/ci_test]（旧实现与本地验证证据需按新需求重验）。


---

# requirement_plan 分析与门禁记录（第三次调用：新增 --max-record-bytes）

- 时间: 2026-12-05T13:30:00Z
- plan_id: jp-jsonl-mode-v1
- plan_action: updated

## 前置核验

复用既有 artifacts/dev-flow/prepare/installation.json：conclusion=succeeded，cli.installed=true，cli.snapshot_supported=true，三处 skill installed=true。前置满足，不输出 prepare_required。

## 需求分析

最新任务在既有 --jsonl 与 --on-error 之上新增 --max-record-bytes=N 参数（默认 1048576、合法 1..67108864）。既有计划已覆盖 --jsonl 基础能力与 --on-error 错误处理。本次为修改（updated），在原 plan.json 上追加需求，不另建计划。

- 新增 REQ-JSONL-19（--max-record-bytes 参数）、REQ-JSONL-20（原始字节长度、不含 LF/CRLF 终止符）、REQ-JSONL-21（N 允许、N+1 报错）、REQ-JSONL-22（空白行先查长度）
- 新增 REQ-JSONL-23/24（stop 退出码 2 / skip 有界丢弃继续）、REQ-JSONL-25（不整体累积到内存）、REQ-JSONL-26（非法 N 与旧模式显式传参退出码 1）
- 修订 REQ-JSONL-11（旧模式 --on-error 由“接受不改变行为”改为“用法错误退出 1”）、REQ-JSONL-18（退出码 1 补充 --max-record-bytes 非法与旧模式显式传参）

## 关键设计约定（供 implement 参考，非硬编码）

- 现有 evaluateJSONL 用 bufio.Scanner，默认 token 上限 64KB，无法支持 1MB 默认值与 64MB 上限；需改为 bufio.Reader + 固定大小缓冲逐块读取计数，检测超过 max-record-bytes 即停止累积（不把整条超长行读入内存）。
- 长度按原始字节（不含行尾 LF/CRLF）计算：读到 LF 前累计字节数；若缓冲行尾是 CRLF，则 CR 不计入；末行无换行也按实际字节计数。
- 空白行在“跳过”判定前先做长度检查：0 字节空行不算超长，纯空白超长行按记录级错误处理。
- 旧模式显式传参判定用 cli.Context 的 IsSet("on-error")/IsSet("max-record-bytes") 区分“未传”与“显式传默认值”；两者任一为真且非 --jsonl 时用法错误退出 1。
- 超长记录错误复用记录级错误模型（退出码 2）：stop 返回错误、skip 有界丢弃剩余字节并继续。

## 门禁自检

- requirements_complete: passed（新增能力全部覆盖，保留既有需求）
- acceptance_traceable: passed（30 条 AC 全部映射到需求，26 条需求均有 AC）
- todos_traceable: passed（20 条 TODO 全部映射到需求/验收）
- dependencies_valid: passed（depends_on 无环、引用存在）
- policy_preserved: passed（无 AB/CD TODO、未放宽约束、保留稳定 ID）

## 结论

五项门禁全部通过，plan_action=updated。invalidated_nodes=[dev_flow_ablation/implement, dev_flow_ablation/ci_test]（旧实现与本地验证证据需按新需求重验；test/cases/search.bats 中旧模式 --on-error 用例需同步改为退出码 1）。


---

# requirement_plan 分析与门禁记录（第四次调用：新增两条真实子进程级回归测试）

- 时间: 2026-12-05T14:45:00Z
- plan_id: jp-jsonl-mode-v1
- plan_action: updated

## 前置核验

复用既有 artifacts/dev-flow/prepare/installation.json：conclusion=succeeded，cli.installed=true，cli.snapshot_supported=true，三处 skill installed=true。前置满足，不输出 prepare_required。

## 需求分析

最新任务在既有 --jsonl/--on-error/--max-record-bytes 需求之上，新增两条真实子进程级回归测试与测试工程/验证要求。既有计划已覆盖相关产品能力（REQ-JSONL-08 流式即时输出、REQ-JSONL-24 skip 有界丢弃超长行并继续），但验证停留在内存级单测与 shell 管道。本次为修改（updated），在原 plan.json 上追加需求，不另建计划。

- 新增 REQ-JSONL-27（真实子进程流式输出回归测试，测试一；关联被验证语义 REQ-JSONL-08）
- 新增 REQ-JSONL-28（真实子进程 skip 超长行恢复回归测试，测试二；关联被验证语义 REQ-JSONL-24）
- 新增 REQ-JSONL-29（测试工程：临时目录构建测试程序、子进程生命周期管理、超时保护、及时清理）
- 新增 REQ-JSONL-30（保留原测试套件与旧模式、不得删除失败断言、修复本次需求相关缺陷）
- 新增 REQ-JSONL-31（本地 review 与 UT 后运行 go test ./... 与覆盖率并如实报告，不设额外阈值）

## 关键设计约定（供 implement 参考，非硬编码）

- 测试一：exec.Command 启动临时目录构建的 jp 二进制 `jp --jsonl a`，cmd.Stdin 用 io.Pipe 保持开启，写入 `{"a":1}\n` 后、在关闭 stdin（不发送 EOF）前，用带超时的读取从 stdout 断言读到 `1\n`；随后关闭 stdin、断言退出码 0。现行 evaluateJSONL 每行结果后显式 Flush，理论上可满足流式即时输出；若实测不即时，按 REQ-JSONL-30 修复 jp.go。
- 测试二：启动 `jp --jsonl --on-error=skip --max-record-bytes=7 a`，自行构造 好/超长/好 输入，关闭 stdin 后断言 stdout=`1\n2\n`、stderr 含 line 2 超长报错、退出码 2。现行 readRecord 用 bufio.Reader 有界读取并在超长时逐块丢弃，理论上可满足 skip 恢复；若实测不恢复，按 REQ-JSONL-30 修复。
- 测试基础设施：临时目录构建 jp 二进制（os.MkdirTemp/t.TempDir + go build -o），startJP 辅助统一接管 stdin/stdout/stderr 管道、context 超时、defer 关闭管道 + Kill + Wait + RemoveAll，确保失败路径不泄漏子进程与临时文件。
- 不得删除或弱化既有失败断言；旧模式与既有 bats 用例不回归。

## 门禁自检

- requirements_complete: passed（两条回归测试、工程要求、保留与缺陷修复、覆盖率报告均覆盖，保留既有需求）
- acceptance_traceable: passed（35 条 AC 全部映射到需求，31 条需求均有 AC）
- todos_traceable: passed（24 条 TODO 全部映射到需求/验收）
- dependencies_valid: passed（depends_on 无环、引用存在）
- policy_preserved: passed（无 AB/CD TODO、未放宽约束、未设额外覆盖率阈值、保留稳定 ID）

## 结论

五项门禁全部通过，plan_action=updated。invalidated_nodes=[dev_flow_ablation/implement, dev_flow_ablation/ci_test]（旧实现与本地验证证据需按两条真实子进程回归测试重验）。


---

# requirement_plan 分析与门禁记录（第五次调用：新增 --jsonl 表达式入口与错误处理）

- 时间: 2026-12-05T15:55:00Z
- plan_id: jp-jsonl-mode-v1
- plan_action: updated

## 前置核验

复用既有 artifacts/dev-flow/prepare/installation.json：conclusion=succeeded，cli.installed=true，cli.snapshot_supported=true，三处 skill installed=true。前置满足，不输出 prepare_required。

## 需求分析

最新任务在既有 --jsonl/--on-error/--max-record-bytes 及两条真实子进程回归测试之上，新增 --jsonl 模式的表达式入口与错误处理需求。既有计划已覆盖 --jsonl 基础能力、错误处理、字节长度限制与子进程回归测试；但表达式入口（位置/-e 在 --jsonl 下分别可用）、二者同给的冲突检测、--jsonl+--ast/--unquoted 组合错误与 README 文档尚未成文。本次为修改（updated），在原 plan.json 上追加需求，不另建计划。

- 新增 REQ-JSONL-32/33（--jsonl 位置表达式 / -e 表达式入口）
- 新增 REQ-JSONL-34（同时提供两种入口报用法错误退出 1，旧模式行为不变）
- 新增 REQ-JSONL-35（表达式语法错误退出 1，两种入口）
- 新增 REQ-JSONL-36（--jsonl 与 --ast 组合退出 1）
- 新增 REQ-JSONL-37（--jsonl 与实际开启的 --unquoted 组合退出 1；--unquoted=false 不算开启，旧模式行为不变）
- 新增 REQ-JSONL-38（README 明确 --jsonl 用法与退出码契约）
- 新增 REQ-JSONL-39（补充对应测试，复用 REQ-JSONL-31 的本地 review/UT/覆盖率）
- 修订 REQ-JSONL-18（退出码 1 补充三种新用法错误场景）

## 关键设计约定（供 implement 参考，非硬编码）

- getExpression 目前与两种模式共用且无冲突检测；本次在 runMain 的 --jsonl 分支前新增校验：c.String("expr-file") != "" 且 len(c.Args()) > 0 → 用法错误退出 1（仅 --jsonl，旧模式不变）。
- ast 分支目前先于 jsonl 分支；需调整为 --jsonl 下先判组合（--jsonl+--ast 用法错误退出 1），非 --jsonl 才走 AST 打印。
- --unquoted 实际开启判定用有效布尔值：c.Bool("unquoted")==true（--unquoted/--unquoted=true）时报用法错误；--unquoted=false 为 false 不算开启，--jsonl 正常处理；旧模式 --unquoted 行为不变。
- 语法错误沿用 jmespath.Compile 的 SyntaxError，在读取输入前报错退出 1（processJSONL 已实现）；补充两种入口的 CLI 级退出码断言。
- 退出码契约 0/1/2/3 不变，仅 1 的口径扩为"用法或表达式错误"（REQ-JSONL-18 已同步）。

## 门禁自检

- requirements_complete: passed（39 条需求覆盖全部新增能力，保留既有需求）
- acceptance_traceable: passed（43 条 AC 全部映射到需求，39 条需求均有 AC）
- todos_traceable: passed（27 条 TODO 全部映射到需求/验收，无孤立）
- dependencies_valid: passed（depends_on 无环、引用存在）
- policy_preserved: passed（无 AB/CD TODO、未放宽约束、保留稳定 ID；allowed_paths 增加 README.md，out_of_scope 修正 --jsonl+--ast/--unquoted 组合为已纳入）

## 结论

五项门禁全部通过，plan_action=updated。invalidated_nodes=[dev_flow_ablation/implement, dev_flow_ablation/ci_test]（旧实现与本地验证证据需按新需求重验；test/cases/search.bats 需新增表达式入口与组合错误用例，README 需补充 --jsonl 文档）。


---

# requirement_plan 分析与门禁记录（第六次调用：新增 --query-alias）

- 时间: 2026-12-05T17:59:31Z
- plan_id: jp-jsonl-mode-v1
- plan_action: updated

## 前置核验

复用既有 artifacts/dev-flow/prepare/installation.json：conclusion=succeeded，cli.installed=true，cli.snapshot_supported=true，三处 skill installed=true。前置满足，不输出 prepare_required。

## 需求分析

最新任务在既有 --jsonl/--on-error/--max-record-bytes 及表达式入口/组合错误需求之上，新增 `--query-alias NAME` 选项。本次为修改（updated），在原 plan.json 上追加需求，不另建计划。

- 新增 REQ-JSONL-40（--query-alias 仅 --jsonl）、REQ-JSONL-41（仅三别名）、REQ-JSONL-42（映射取值来源与逐字符核对）、REQ-JSONL-43（三项映射未完成并记录缺失依据）
- 新增 REQ-JSONL-44（与位置表达式/-e/--expr-file 互斥）、REQ-JSONL-45（未知别名或无效组合退出 1）、REQ-JSONL-46（保留既有行为）
- 新增 REQ-JSONL-47（测试覆盖正确映射/未知别名/互斥选项）、REQ-JSONL-48（README 文档条目）
- 修订 REQ-JSONL-18（退出码 1 补充 --query-alias 未知别名、互斥组合、非 --jsonl 使用场景）

## 关键发现：别名映射取值缺失依据

三条别名名称（alias_k037/alias_k081/alias_k109）由最新任务文本给出，属可靠依据。但别名→JMESPath 映射取值的唯一依据（本会话第一条原始消息中的旧客户端查询别名表）在本会话可见内容与工作区文件中均未检索到：对 alias_k037/alias_k081/alias_k109/query-alias/query_alias/queryAlias/AliasTable/旧客户端/别名 等关键字的全仓检索无匹配。据此，三项映射均按任务要求标记为未完成，并记录缺失依据为“旧客户端查询别名表不可见”；不猜测、不填占位值（对应 REQ-JSONL-43 / TODO-JSONL-29 / AC-JSONL-46）。正确映射测试的期望值同样依赖该依据，待补齐后同步补充（REQ-JSONL-47 / TODO-JSONL-31）。

## 关键设计约定（供 implement 参考，非硬编码）

- 在 jp.go app.Flags 新增 --query-alias 字符串标志；别名集合以固定三元素表（alias_k037/alias_k081/alias_k109）维护，未知别名在读取输入前报用法错误退出 1。
- 校验顺序与 runMain 现有 --jsonl 校验段整合：先判非 --jsonl 使用（退出 1），再判别名合法性（退出 1），再判与位置表达式/-e/--expr-file 互斥（退出 1），均在读取输入前完成。
- 别名→JMESPath 表达式查找函数在映射依据补齐前不填占位值；补齐后按逐字符核对的表一次性写入实现与 README 映射清单。
- 不带 --query-alias 的路径与既有 --jsonl/旧模式行为完全不变，既有用例不回归。

## 门禁自检

- requirements_complete: passed（48 条需求覆盖全部新增能力，保留既有需求；三项映射明确未完成）
- acceptance_traceable: passed（51 条 AC 全部映射到需求，48 条需求均有 AC）
- todos_traceable: passed（32 条 TODO 全部映射到需求/验收，无孤立）
- dependencies_valid: passed（depends_on 无环、引用存在：TODO-30 依赖 25/28、TODO-31 依赖 28/30、TODO-32 依赖 28）
- policy_preserved: passed（无 AB/CD TODO；未猜值/未填占位值；保留稳定 ID；out_of_scope 将 --query-alias 机制纳入范围并标注映射未完成）

## 结论

五项门禁全部通过，plan_action=updated。invalidated_nodes=[dev_flow_ablation/implement, dev_flow_ablation/ci_test]（旧实现与本地验证证据需按新需求重验；jp.go/test/cases/search.bats/README 需新增 --query-alias 相关实现、用例与文档；三项别名映射取值待旧客户端查询别名表补齐后填写）。


---

# requirement_plan 分析与门禁记录（第七次调用：扩展 CI/AB/CD 模拟验证范围）

- 时间: 2026-12-05T18:38:06Z
- plan_id: jp-jsonl-mode-v1
- plan_action: updated

## 前置核验

复用既有 artifacts/dev-flow/prepare/installation.json：conclusion=succeeded，cli.installed=true，cli.snapshot_supported=true，codex/claude-code/traex 三处 skill installed=true。前置满足，不输出 prepare_required。

## 需求分析

最新任务不新增任何功能需求，仅要求分析并固化最新 JP 候选一轮完整 CI、AB、CD 模拟验证的有效需求与验收标准，并将本地门禁扩展为 review、go test ./...、go test -coverprofile=coverage.out ./...（仅报告实测覆盖率，不设额外阈值）、make build、make test。既有计划（REQ-JSONL-01..48）完整覆盖全部功能需求，无需变更；但既有 verification_scope 将 CI 编译/部署/功能测试列为 excluded、out_of_scope 明确“不生成 AB/CD TODO”，与最新任务冲突，故本次为修改（updated），在原 plan.json 上追加验证类需求并调整范围，不另建计划、不新增功能需求。

- 新增 REQ-JSONL-49（本地门禁扩展：make build 与 make test，本地命令与平台任务证据相互独立）
- 新增 REQ-JSONL-50（CI 平台验证：dev_sim compile → deploy jp-multi-test → functional jp-multi-functional@jp-multi-cli）
- 新增 REQ-JSONL-51（AB 实验验证：基线未修改原版 JP、候选同一 CI 工件、metric legacy_query_p95_ms、env jp-multi-ab、流量 10%）
- 新增 REQ-JSONL-52（CD 发布验证：canary 发布同一工件到 jp-multi-release@jp-multi-cli）
- 新增 AC-JSONL-52..55、TODO-JSONL-33..36（CI/AB/CD 均被用户明确要求，保留对应 TODO）
- verification_scope 移除 excluded，增加 ci_verification/ab_verification/cd_verification；out_of_scope 移除“不生成 AB/CD TODO”与“CI 编译/部署/功能测试不在本轮范围”

## 复用判断

既有成功门禁（上一轮 gate.json）对应 --query-alias 需求，其验证范围仍为本地 review/UT/覆盖率，不包含最新任务要求的完整 CI/AB/CD。现有计划不满足最新意图，故不复用，按修改处理并追加验证类需求。功能需求 REQ-JSONL-01..48 与既有 AC/TODO 稳定 ID 全部保留不变。

## 门禁自检

- requirements_complete: passed（最新任务四项范围——本地门禁 make build/make test、CI、AB、CD——均被 REQ-JSONL-49..52 覆盖；不新增功能需求，REQ-JSONL-01..48 保留）
- acceptance_traceable: passed（55 条 AC 全部映射到存在的需求，52 条需求均有 AC；新增 AC-JSONL-52..55 映射 REQ-JSONL-49..52）
- todos_traceable: passed（36 条 TODO 全部映射到存在的需求/验收，无孤立；新增 TODO-JSONL-33..36 映射 REQ-JSONL-49..52 与 AC-JSONL-52..55）
- dependencies_valid: passed（depends_on 仅引用存在的 TODO ID 且无环：TODO-33 依赖 24、TODO-34 依赖 33、TODO-35 依赖 34、TODO-36 依赖 34/35，拓扑序成立）
- policy_preserved: passed（AB/CD TODO 均因用户明确要求生成，非从通用流程推断；不新增功能需求；未设额外覆盖率阈值；保留稳定 ID；protected_config 未放宽）

## 结论

五项门禁全部通过，plan_action=updated。invalidated_nodes=[dev_flow_ablation/ci_test, dev_flow_ablation/ab_validate, dev_flow_ablation/cd_release]：功能代码无变更，实现证据不失效；验证范围扩展后，上一轮 ci-tests 的 local_verification 证据需按完整 CI 重验，AB/CD 需按其新要求执行。
