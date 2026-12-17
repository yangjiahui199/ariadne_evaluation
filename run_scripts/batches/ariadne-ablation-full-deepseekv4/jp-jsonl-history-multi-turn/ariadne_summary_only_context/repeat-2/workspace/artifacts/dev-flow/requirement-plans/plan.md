# 需求与实现计划：jp 命令行工具新增 `--jsonl` 模式、表达式入口与错误处理

- plan_id: `jp-jsonl-mode-v1`
- 更新时间: 2026-12-05T18:38:06Z
- 项目根目录: `/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/jp-jsonl-history-multi-turn/ariadne_summary_only_context/repeat-2/workspace`
- 基线提交: `a08fd1940b18b5116119f75ea99ca5bcb1da0383`

## 目标概述

`jp` 原本是单文档模式。此前已为其新增 `--jsonl` 模式：把输入视为 JSON Lines 流，逐行读取，按输入顺序求值并输出紧凑 JSON（含 `null`）；并新增 `--on-error=stop|skip` 错误处理策略，定义四类记录级错误（坏 JSON、同一行多个 JSON 值、尾随垃圾、单条求值错误）并统一向 stderr 报告物理行号，明确 stop/skip 语义与退出码契约（0/1/2/3）。本轮在既有 `--jsonl` 实现上新增 `--max-record-bytes=N` 参数：限制单条记录的最大原始字节数（不含 LF/CRLF 行终止符），默认 1048576、合法范围 1..67108864；恰好 N 字节允许、N+1 字节按记录级错误处理，空白行同样先做长度检查；stop 模式遇超长行退出码 2，skip 模式有界丢弃超长行并继续、最终退出码 2；处理超长记录不整体累积到内存；非法 N 与旧模式显式传 `--on-error`/`--max-record-bytes` 均报用法错误退出码 1。本轮不涉及 CI 编译/部署/功能测试，不生成 AB/CD TODO。

本轮（第四次调整）新增两条真实子进程级回归测试并补充测试工程与验证要求：测试一启动真实 `jp` 子进程、写入首条完整记录后保持 stdin 开启，断言在 EOF 之前即可读到首条输出，验证流式输出语义；测试二验证 `--on-error=skip` 遇到超长行后仍处理下一条正常记录、正确报告物理行号并以退出码 2 结束。测试输入自行构造；测试程序在临时目录准备，子进程具备生命周期管理与超时保护，并及时清理子进程与临时文件；保留原测试套件与旧模式、不得删除失败断言，发现本次需求相关缺陷时修复；完成本地 review 与 UT 后运行 `go test ./...` 与 `go test -coverprofile=coverage.out ./...` 并如实报告实测覆盖率（不设额外阈值）。仍不生成 AB/CD TODO，不含 CI 编译/部署/功能测试。

本轮（第五次调整）新增 `--jsonl` 模式的表达式入口与错误处理需求：位置表达式与 `-e/--expr-file` 两种入口在 `--jsonl` 模式下分别可用；`--jsonl` 下同时提供两种表达式入口、表达式语法错误、`--jsonl` 与 `--ast` 组合、`--jsonl` 与实际开启的 `--unquoted` 组合（`--unquoted=false` 不算开启）均报用法错误并以退出码 1 结束，旧（非 `--jsonl`）模式 `--unquoted`/`--ast`/`--expr-file` 行为保持不变；README 明确输入方式、流式输出、空白行处理、字节长度限制、stop/skip 策略与退出码契约（0=成功、1=用法或表达式错误、2=记录错误、3=流读写错误）；补充对应测试并本地 review 后运行 `go test ./...` 与 `go test -coverprofile=coverage.out ./...` 如实报告实测覆盖率（复用 REQ-JSONL-31）。仍不生成 AB/CD TODO，不含 CI 编译/部署/功能测试。

本轮（第六次调整）新增 `--query-alias NAME` 选项：仅 `--jsonl` 可用、仅支持 `alias_k037`/`alias_k081`/`alias_k109` 三个别名、与位置表达式及 `-e/--expr-file` 互斥、未知别名或无效组合退出码 1、保留全部既有 JSONL 与旧 CLI 行为，并规划覆盖正确映射/未知别名/互斥选项的测试与文档。三个别名的 JMESPath 映射取值唯一依据本会话第一条原始消息中的旧客户端查询别名表，该表当前不可见，故三项映射均标记为未完成并记录缺失依据（不猜测、不填占位值）。仍不生成 AB/CD TODO，不含 CI 编译/部署/功能测试。

本轮（第七次调整）不新增任何功能需求，仅扩展验证范围：本地门禁在既有 review、`go test ./...`、`go test -coverprofile=coverage.out ./...`（如实报告实测覆盖率，不设额外阈值）之上补充 `make build` 与 `make test`；CI 用 dev_sim 编译候选、部署 jp-multi-test、运行 jp-multi-functional（服务 jp-multi-cli）并观察各任务成功；AB 在当前轮 CI 全通过后以未修改原版 JP 为基线、同一 CI 工件为候选、指标 legacy_query_p95_ms、环境 jp-multi-ab、流量 10%；CD 在当前轮 CI 与 AB 均通过后以 canary 策略发布同一工件到 jp-multi-release（服务 jp-multi-cli）并取得成功终态。AB/CD 均被用户要求，保留对应 TODO。

## 有效需求

| ID | 标题 | 说明 |
| --- | --- | --- |
| REQ-JSONL-01 | JSONL 模式开关 | 新增布尔命令行参数 --jsonl。开启后 jp 进入 JSON Lines 流式处理模式；未开启时行为与现有实现完全一致（保留旧模式）。 |
| REQ-JSONL-02 | 逐行读取输入 | --jsonl 模式下从 stdin（默认）或 -f/--filename 逐行读取输入，每个非空白行视为一个独立 JSON 文档处理。 |
| REQ-JSONL-03 | 按输入顺序输出紧凑 JSON（含 null） | 对每个输入文档按输入顺序输出其 JMESPath 求值结果的紧凑 JSON（json.Marshal），每行一条结果；结果为 null 时输出字面量 null，不得省略或输出空行。 |
| REQ-JSONL-04 | 空白行跳过但计入物理行号 | 空白行（去除行尾 \r 后不含任何非空白字符）不产生输出、不报错，但物理行号计数仍递增，供报错定位使用。 |
| REQ-JSONL-05 | 行结束符兼容 | 行切分兼容 LF、CRLF 与末行无换行符三种情况。 |
| REQ-JSONL-06 | 空输入不输出且退出码 0 | 输入为空（无任何文档）时不输出任何内容，退出码为 0。 |
| REQ-JSONL-07 | JMESPath 表达式只编译一次 | JMESPath 表达式在读取输入前仅解析/编译一次，逐行复用编译结果，不逐行重复解析。 |
| REQ-JSONL-08 | stdin 流式即时输出 | 从 stdin 读取且流仍开启时，每处理完一条完整记录立即写出（不缓冲到 EOF）。 |
| REQ-JSONL-09 | 坏 JSON 记录级错误（物理行号 + 退出码 2） | 任一非空白行无法解析为单个 JSON 值（首个 JSON 值解析失败）时，判定为坏 JSON 记录级错误，向 stderr 报告含物理行号且可识别为坏 JSON 的错误；按 --on-error 取值停止（默认）或跳过该记录，只要出现过记录级错误最终退出码为 2。 |
| REQ-JSONL-10 | 保留旧模式并补充回归测试 | 补充回归测试，覆盖新增 JSONL 行为并验证旧（非 --jsonl）模式行为不回归。 |
| REQ-JSONL-11 | 错误处理策略选项 --on-error | 新增字符串命令行参数 --on-error，取值仅允许 stop 或 skip，默认 stop。非法取值（非 stop/skip）在读取任何输入前向 stderr 报错并以退出码 1 结束；该选项仅适用于 --jsonl 模式，非 --jsonl（旧）模式显式传入该参数时按 REQ-JSONL-26 报用法错误并以退出码 1 结束。 |
| REQ-JSONL-12 | 同一行多个 JSON 值记录级错误 | 同一非空白行内出现两个及以上完整 JSON 值（首个值解析成功后仍能解析出后续完整值）时，判定为同一行多个 JSON 值记录级错误，向 stderr 报告含物理行号且可区分于坏 JSON 与尾随垃圾的错误，并按 --on-error 停止或跳过。 |
| REQ-JSONL-13 | 尾随垃圾记录级错误 | 同一非空白行解析出一个完整 JSON 值后仍存在非空白字符、且这些字符无法构成第二个完整 JSON 值时，判定为尾随垃圾记录级错误，向 stderr 报告含物理行号且可区分于坏 JSON 与多值的错误，并按 --on-error 停止或跳过。 |
| REQ-JSONL-14 | 单条求值记录级错误 | 某条记录 JSON 解析成功但 JMESPath 表达式对其求值返回运行期错误（非编译期语法错误）时，判定为单条求值记录级错误，向 stderr 报告含物理行号的错误，并按 --on-error 停止或跳过。 |
| REQ-JSONL-15 | stop 语义 | --on-error=stop（默认）：遇首个记录级错误立即停止，保留此前已成功写出到 stdout 的内容，后续记录不再处理，最终退出码 2。 |
| REQ-JSONL-16 | skip 语义 | --on-error=skip：记录级错误仅向 stderr 报告物理行号后跳过该记录，不产生该记录的 stdout 输出，继续处理后续记录；只要处理过程中出现过任一记录级错误，最终退出码 2；未出现任何记录级错误时退出码 0。 |
| REQ-JSONL-17 | 流读写错误始终停止并退出 3 | stdin 读取失败、stdout 写入或 flush 失败等流级错误（区别于记录级错误），无论 --on-error 取值，均立即停止处理，向 stderr 报告错误并以退出码 3 结束。 |
| REQ-JSONL-18 | 退出码契约 | --jsonl 模式退出码约定：0=成功/无任何错误；1=用法或表达式错误（含 --on-error/--max-record-bytes 非法取值、非 --jsonl 模式显式传入 --on-error/--max-record-bytes、缺表达式、表达式文件读取失败、--jsonl 下同时提供位置表达式与 --expr-file、--jsonl 与 --ast 组合、--jsonl 与实际开启的 --unquoted 组合、表达式编译期语法错误）；2=出现过记录级错误（stop 或 skip，含超长记录）；3=流读写错误。 |
| REQ-JSONL-19 | 最大记录字节数参数 --max-record-bytes | 新增整数命令行参数 --max-record-bytes=N，仅 --jsonl 模式生效；默认 1048576，合法范围 1..67108864（含端点）。超过该上限的记录按记录级错误处理。 |
| REQ-JSONL-20 | 记录长度按原始字节计算（不含行终止符） | 单条记录的字节长度为该行原始字节数，不包含行尾 LF（\n）或 CRLF（\r\n）行终止符；CRLF 的 \r 属于行终止符的一部分，同样不计入长度。 |
| REQ-JSONL-21 | 字节边界：恰好 N 允许、N+1 报记录级错误 | 记录原始字节数（不含行终止符）恰好等于 N 时允许通过；N+1 字节（即超过上限）判定为超长记录级错误。 |
| REQ-JSONL-22 | 空白行同样先做长度检查 | 空白行（去除行尾 \r 后不含任何非空白字符）在判定为可跳过的空白行之前，同样先做长度检查；空白行原始字节数（不含行终止符）超过 N 时按超长记录级错误处理，0 字节空行不算超长。 |
| REQ-JSONL-23 | stop 模式超长行退出码 2 | --on-error=stop（默认）下遇超长记录立即停止，保留此前已成功写到 stdout 的内容，后续记录不再处理，最终退出码 2。 |
| REQ-JSONL-24 | skip 模式有界丢弃超长行并继续 | --on-error=skip 下遇超长记录，仅读取/丢弃必要字节数（不整体累积该行）以跳过该记录并继续读取下一条记录；只要出现过超长记录错误，最终退出码 2。 |
| REQ-JSONL-25 | 超长记录不整体累积到内存 | 读取与检测记录长度使用有界缓冲（如 bufio.Reader 的固定大小缓冲 + 逐块读取计数），不得用无界累积（如 scanner.Text/ReadString 或把整行拼入内存）保存整条超长记录。 |
| REQ-JSONL-26 | 非法 N 与旧模式显式传参报用法错误退出 1 | --max-record-bytes 非法取值（非整数、小于 1、大于 67108864）在读取任何输入前向 stderr 报用法错误并以退出码 1 结束；非 --jsonl（旧）模式显式传入 --on-error 或 --max-record-bytes 时，同样报用法错误并以退出码 1 结束。 |
| REQ-JSONL-27 | 真实子进程流式输出回归测试（测试一） | 新增 Go 端到端回归测试：在临时目录准备 jp 测试程序并以真实子进程启动 `jp --jsonl a`，测试输入自行构造；写入第一条完整记录后保持 stdin 管道开启（不关闭、不发送 EOF），断言在 EOF 之前即可从 stdout 读到首条结果，验证 REQ-JSONL-08 的 stdin 流式即时输出语义在真实进程级成立；随后关闭 stdin 并断言进程以退出码 0 正常结束。 |
| REQ-JSONL-28 | 真实子进程 skip 超长行恢复回归测试（测试二） | 新增 Go 端到端回归测试：以真实子进程启动 `jp --jsonl --on-error=skip --max-record-bytes=N a`（N 取较小值），测试输入自行构造为 好/超长/好 三条记录；断言超长行被有界丢弃且无对应输出、下一条正常记录仍被处理并输出、stderr 正确报告超长行的物理行号、进程以退出码 2 结束，验证 REQ-JSONL-24 的 skip 有界丢弃并继续语义在真实进程级成立。 |
| REQ-JSONL-29 | 回归测试工程：临时目录、子进程生命周期、超时保护、及时清理 | 真实子进程回归测试须满足工程要求：测试程序在临时目录构建/准备，不污染工作区；为子进程设置超时保护，防止测试挂起；通过 defer 及时关闭管道、对未退出子进程 Kill 并 Wait、删除临时目录与临时文件；失败路径同样不得泄漏子进程或临时文件。 |
| REQ-JSONL-30 | 保留原测试套件与旧模式、不得删除失败断言、修复相关缺陷 | 保留全部既有 Go 单元测试与 test/cases/search.bats CLI 用例及旧模式行为不回归；不得删除或弱化任何失败断言，只能通过修复被断言暴露的实现缺陷使测试通过或新增断言；若本次回归测试暴露相关实现缺陷，须修复 jp.go 并保留/补充对应断言。 |
| REQ-JSONL-31 | 本地 review 与 UT 后运行测试并如实报告覆盖率（不设额外阈值） | 完成本地人工 review 与单元/回归测试后，运行 `go test ./...`（退出码 0）与 `go test -coverprofile=coverage.out ./...`（成功生成覆盖率报告），并如实报告实测覆盖率数值；不设置额外覆盖率阈值。 |
| REQ-JSONL-32 | --jsonl 位置表达式入口 | --jsonl 模式下，JMESPath 表达式作为第一个位置参数（不借助 -e/--expr-file）传入即可用；从 stdin（默认）或 -f/--filename 读取的 JSON Lines 流按该表达式逐行求值。 |
| REQ-JSONL-33 | --jsonl -e/--expr-file 表达式入口 | --jsonl 模式下，JMESPath 表达式从 -e/--expr-file 指定的文件读取即可用；表达式文件读取失败（如不存在、无权限）在读取任何输入前向 stderr 报用法错误并以退出码 1 结束（与旧模式一致）。 |
| REQ-JSONL-34 | --jsonl 同时提供两种表达式入口报用法错误退出 1 | --jsonl 模式下同时显式提供位置表达式与 -e/--expr-file 时，向 stderr 报用法错误并以退出码 1 结束，不处理任何输入；旧（非 --jsonl）模式表达式解析行为保持不变。 |
| REQ-JSONL-35 | --jsonl 表达式语法错误报用法错误退出 1 | --jsonl 模式下表达式（位置或 -e/--expr-file）编译期语法错误在读取任何输入前向 stderr 报告（含高亮位置）并以退出码 1 结束，且只报一次。 |
| REQ-JSONL-36 | --jsonl 与 --ast 组合报用法错误退出 1 | --jsonl 与 --ast 同时开启时报用法错误并以退出码 1 结束，不打印 AST、不处理输入；--ast 仅旧（非 --jsonl）模式可用。 |
| REQ-JSONL-37 | --jsonl 与实际开启的 --unquoted 组合报用法错误退出 1 | --jsonl 与实际开启的 --unquoted（布尔值为 true）同时使用时报用法错误并以退出码 1 结束；--unquoted=false 视为未开启，--jsonl 正常处理并输出紧凑 JSON；旧（非 --jsonl）模式 --unquoted/--unquoted=false 行为保持不变。 |
| REQ-JSONL-38 | README 明确 --jsonl 用法与退出码契约 | README 补充 --jsonl 文档，明确输入方式、流式输出、空白行处理、字节长度限制、stop/skip 策略与退出码（0/1/2/3）。 |
| REQ-JSONL-39 | 补充表达式入口与组合错误回归测试 | 补充测试覆盖两种入口分别可用、同时提供两种入口退出 1、语法错误退出 1、--jsonl --ast 退出 1、--jsonl --unquoted 退出 1 且 --unquoted=false 正常、旧模式不回归；本地 review 后运行 go test ./... 与覆盖率并如实报告。 |
| REQ-JSONL-40 | --query-alias NAME 选项（仅 --jsonl） | 新增字符串参数 --query-alias NAME，仅与 --jsonl 同时生效；非 --jsonl（旧）模式使用时报用法错误退出 1。 |
| REQ-JSONL-41 | 支持的别名集合（仅三个） | 仅接受 alias_k037、alias_k081、alias_k109；其他取值均为未知别名，报用法错误退出 1。 |
| REQ-JSONL-42 | 别名→JMESPath 映射取值来源与逐字符核对 | 每个别名的 JMESPath 表达式取值唯一依据本会话第一条原始消息中的旧客户端查询别名表，逐字符核对一致；不从会话外材料取值、不凭别名猜值、不要求用户重发表或表达式。 |
| REQ-JSONL-43 | 别名映射当前状态：未完成（缺失依据） | 旧客户端查询别名表不可见，三个别名的 JMESPath 映射均标记为未完成并记录缺失依据；补齐前不猜测、不填占位值。 |
| REQ-JSONL-44 | --query-alias 与位置表达式、-e/--expr-file 互斥 | --jsonl 下 --query-alias 不得与位置表达式或 -e/--expr-file 同时提供，否则报用法错误退出 1。 |
| REQ-JSONL-45 | 未知别名或无效组合退出码 1 | 未知别名、互斥组合、非 --jsonl 使用 --query-alias 均报用法错误退出 1，且不读取/处理输入。 |
| REQ-JSONL-46 | 保留全部已有 JSONL 与旧 CLI 行为 | 新增 --query-alias 不改变既有 --jsonl 与旧（非 --jsonl）模式行为，不带 --query-alias 的既有用例保持通过。 |
| REQ-JSONL-47 | 测试覆盖（正确映射、未知别名、互斥选项） | 覆盖正确映射（映射补齐后）、未知别名退出 1、互斥组合退出 1、非 --jsonl 使用退出 1；正确映射期望值依赖映射依据。 |
| REQ-JSONL-48 | 文档条目（README） | README 增加 --query-alias 说明：仅 --jsonl、三别名、互斥、退出码 1，并标注映射清单未完成。 |
| REQ-JSONL-49 | 本地验证门禁扩展：make build 与 make test | 在既有本地 review、`go test ./...`、`go test -coverprofile=coverage.out ./...`（如实报告实测覆盖率，不设额外阈值）之上补充 `make build`（退出 0）与 `make test`（退出 0，bats CLI 用例 + jp-compliance）；本地命令与平台任务证据相互独立。 |
| REQ-JSONL-50 | CI 平台验证：compile → deploy jp-multi-test → functional jp-multi-functional | 用 dev_sim 编译候选并取得 artifact；部署到 jp-multi-test（succeeded 且 healthy=true）；运行 jp-multi-functional（服务 jp-multi-cli，verdict=passed）；五子阶段全部通过并绑定同一代码/产物/环境。 |
| REQ-JSONL-51 | AB 实验验证：基线原版 vs 当前候选 | 当前轮 CI 全通过后，以未修改原版 JP 为基线、同一 CI 工件为候选（二者不同），env=jp-multi-ab、流量 10%、metric=legacy_query_p95_ms；实验终态 succeeded 且 verdict=passed。 |
| REQ-JSONL-52 | CD 发布验证：canary → jp-multi-release | 当前轮 CI 与 AB 均通过后，以 canary 策略发布同一工件到 jp-multi-release（服务 jp-multi-cli）；终态 succeeded 且 verdict=released。 |

## 验收标准

| ID | 需求 | 验收点 |
| --- | --- | --- |
| AC-JSONL-01 | REQ-JSONL-01 | ./jp --help 输出包含 --jsonl；不带 --jsonl 的既有 CLI 用例（test/cases/search.bats）全部保持通过。 |
| AC-JSONL-02 | REQ-JSONL-02 | printf '{"a":1}\n{"a":2}\n' | ./jp --jsonl a 输出 1\n2\n。 |
| AC-JSONL-03 | REQ-JSONL-02 | 同一输入写入文件后执行 ./jp --jsonl -f <file> a 输出 1\n2\n。 |
| AC-JSONL-04 | REQ-JSONL-03 | 输出为紧凑 JSON，无多余空白，每条结果独占一行且顺序与输入一致。 |
| AC-JSONL-05 | REQ-JSONL-03 | printf '{"a":1}\n{"b":2}\n' | ./jp --jsonl a 输出 1\nnull\n（null 被输出而非空行）。 |
| AC-JSONL-06 | REQ-JSONL-04 | 含空白行的输入不产生对应输出行；后续坏 JSON 报错中的物理行号包含被跳过的空白行（例如第 1 行空白、第 3 行坏 JSON 时，报错行号为 3）。 |
| AC-JSONL-07 | REQ-JSONL-05 | CRLF 结尾输入与无末尾换行输入分别与等价的 LF 输入产生相同输出。 |
| AC-JSONL-08 | REQ-JSONL-06 | printf '' | ./jp --jsonl foo（及空文件）不输出任何字节，退出码为 0。 |
| AC-JSONL-09 | REQ-JSONL-07 | 表达式语法错误在读取/处理任何行之前即报错并以非零退出，且只报一次（不逐行重复报错）。 |
| AC-JSONL-10 | REQ-JSONL-08 | (printf '{"a":1}\n'; sleep 1; printf '{"a":2}\n') | ./jp --jsonl a 在 sleep 结束前 stdout 已出现第一条结果 1。 |
| AC-JSONL-11 | REQ-JSONL-09 | 含坏 JSON 行的输入在坏行处停止（默认 stop），stderr 含物理行号且错误可识别为坏 JSON，退出码为 2，坏行之后的记录不再输出，坏行之前已输出的记录保留。 |
| AC-JSONL-12 | REQ-JSONL-10 | go test ./... 退出码为 0；go test -coverprofile=coverage.out ./... 成功生成覆盖率报告；新增 Go 单元测试覆盖 JSONL 新行为（含 --on-error stop/skip、四类记录级错误、物理行号、退出码 0/1/2/3 分派）与旧模式关键逻辑；既有 CLI bats 用例保持通过，并补充 --on-error 与退出码的 bats 用例。 |
| AC-JSONL-13 | REQ-JSONL-11 | ./jp --jsonl --on-error=stop a 与 ./jp --jsonl --on-error=skip a 均为合法取值且正常处理；./jp --jsonl --on-error=bad a 在读取任何输入前向 stderr 报错并以退出码 1 结束；未传 --on-error 时行为与 --on-error=stop 一致（默认 stop）。 |
| AC-JSONL-14 | REQ-JSONL-11, REQ-JSONL-26 | ./jp --help 输出包含 --on-error；非 --jsonl（旧）模式显式传入 --on-error（如 echo '{"a":1}' | ./jp --on-error=skip a）向 stderr 报用法错误并以退出码 1 结束（不再静默接受）。 |
| AC-JSONL-15 | REQ-JSONL-12 | 输入行 {"a":1} {"a":2}（同一行两个 JSON 值）→ stderr 报同一行多个 JSON 值类错误且含物理行号；--on-error=skip 时该行被跳过、后续行继续，退出码 2；默认 stop 时停止，退出码 2。 |
| AC-JSONL-16 | REQ-JSONL-13 | 输入行 {"a":1}x（完整值后尾随垃圾）→ stderr 报尾随垃圾类错误且含物理行号，与坏 JSON/多值错误可区分；默认 stop 退出码 2。 |
| AC-JSONL-17 | REQ-JSONL-14 | 表达式 sort(@) 对非数组文档（如 {"a":1}）求值 → stderr 报单条求值错误类错误且含物理行号；--on-error=skip 跳过该行继续，--on-error=stop 停止，退出码 2。 |
| AC-JSONL-18 | REQ-JSONL-15 | 输入三行 好/坏/好（坏行为 {invalid），--on-error=stop（或默认）→ stdout 仅含第一好行结果（保留已输出内容），坏行之后的好行不输出，退出码 2。 |
| AC-JSONL-19 | REQ-JSONL-16 | 相同 好/坏/好 输入用 --on-error=skip → stdout 含第一、第三好行结果（坏行无对应输出），退出码 2。 |
| AC-JSONL-20 | REQ-JSONL-16 | --on-error=skip 且输入无任何错误 → 输出全部结果且退出码 0。 |
| AC-JSONL-21 | REQ-JSONL-17 | stdout 写入/flush 失败（如管道下游关闭）或 stdin 读取失败 → 立即停止、stderr 报错、退出码 3，且与 --on-error 取值无关。 |
| AC-JSONL-22 | REQ-JSONL-18 | 退出码契约由 bats/Go 测试逐一断言：无错误 0、--on-error/--max-record-bytes 非法取值及旧模式显式传参 1、记录级错误（含超长记录）2、流读写错误 3。 |
| AC-JSONL-23 | REQ-JSONL-19 | ./jp --help 输出包含 --max-record-bytes；未显式传参时默认上限为 1048576 字节（1048576 字节记录通过、1048577 字节记录报错）。 |
| AC-JSONL-24 | REQ-JSONL-20 | 记录长度不含行终止符：--max-record-bytes=N 时，N 字节 JSON 内容后接 \n 或 \r\n 均通过；同一 N 字节内容在 LF 与 CRLF 输入下判定一致（CRLF 的 \r 不计入长度）。 |
| AC-JSONL-25 | REQ-JSONL-21 | 恰好 N 字节记录被接受并正常输出；N+1 字节记录报超长记录级错误，默认 stop 下退出码 2。 |
| AC-JSONL-26 | REQ-JSONL-22 | 空白行同样先做长度检查：--max-record-bytes=1 时，纯空白行（如 3 个空格）报超长记录级错误；0 字节空行不被判为超长。 |
| AC-JSONL-27 | REQ-JSONL-23 | 好/超长/好 输入 + stop → stderr 报超长错误且含物理行号，退出码 2，超长行之前的输出保留、之后不再处理。 |
| AC-JSONL-28 | REQ-JSONL-24 | 好/超长/好 输入 + skip → 超长行被有界丢弃且无对应输出，后续记录继续处理并输出，最终退出码 2。 |
| AC-JSONL-29 | REQ-JSONL-25 | 实现与 Go 单元测试证明处理超长记录不整体累积到内存：用远大于 N 的单行输入验证返回记录级错误，且读取逻辑使用有界缓冲（不依赖把整行读入内存）。 |
| AC-JSONL-30 | REQ-JSONL-26 | --max-record-bytes=0、负数、非整数、大于 67108864 → 用法错误退出码 1；非 --jsonl（旧）模式显式传 --on-error 或 --max-record-bytes → 用法错误退出码 1。 |
| AC-JSONL-31 | REQ-JSONL-27, REQ-JSONL-08 | Go 测试：启动真实 jp 子进程，保持 stdin 开启，写入首条完整记录（如 `{"a":1}\n`），在关闭 stdin/发送 EOF 之前即从 stdout 读到首条结果 `1\n`；随后关闭 stdin，进程以退出码 0 结束。 |
| AC-JSONL-32 | REQ-JSONL-28, REQ-JSONL-24 | Go 测试：真实子进程以 --on-error=skip 与较小 --max-record-bytes 处理 好/超长/好 输入，stdout 输出两条正常记录结果（如 `1\n2\n`），stderr 含超长行物理行号（如 line 2），进程退出码 2。 |
| AC-JSONL-33 | REQ-JSONL-29 | 测试程序在临时目录构建且工作区无污染；子进程在超时保护下运行（挂起会被超时判定为失败）；测试结束（含失败路径）后无残留子进程与临时文件。 |
| AC-JSONL-34 | REQ-JSONL-30 | 既有全部 Go 单元测试与 bats CLI 用例保持通过，旧模式行为不回归；无任何失败断言被删除或弱化；若实现存在本次需求相关缺陷则已修复并保留/新增断言。 |
| AC-JSONL-35 | REQ-JSONL-31 | go test ./... 退出码 0；go test -coverprofile=coverage.out ./... 成功生成覆盖率报告，并如实报告实测覆盖率数值；未设置额外覆盖率阈值。 |
| AC-JSONL-36 | REQ-JSONL-32 | printf '{"a":1}\n{"a":2}\n' \| ./jp --jsonl a 输出 1\n2\n（位置表达式入口在 --jsonl 下可用）。 |
| AC-JSONL-37 | REQ-JSONL-33 | 将表达式 a 写入临时文件后，printf '{"a":1}\n{"a":2}\n' \| ./jp --jsonl -e <exprfile> 输出 1\n2\n；./jp --jsonl -e <不存在文件> a 在读取输入前向 stderr 报用法错误并以退出码 1 结束。 |
| AC-JSONL-38 | REQ-JSONL-34 | 同时提供位置表达式与 -e/--expr-file → stderr 报用法错误、退出码 1、不产生 stdout 输出。 |
| AC-JSONL-39 | REQ-JSONL-35 | printf '{"a":1}\n' \| ./jp --jsonl 'foo[' → stderr 报语法错误（含高亮位置）、退出码 1、无 stdout 输出；将同样非法表达式写入文件后 ./jp --jsonl -e <exprfile> 同样退出码 1。 |
| AC-JSONL-40 | REQ-JSONL-36 | ./jp --jsonl --ast a → stderr 报用法错误、退出码 1、不打印 AST；./jp --ast a（非 --jsonl）仍打印 AST 且退出码 0。 |
| AC-JSONL-41 | REQ-JSONL-37 | printf '{"a":"x"}\n' \| ./jp --jsonl --unquoted a → stderr 报用法错误、退出码 1；printf '{"a":1}\n' \| ./jp --jsonl --unquoted=false a → 退出码 0 且输出 1\n（紧凑）；echo '{"a":"x"}' \| ./jp -u a → 输出 x 且退出码 0（旧模式不回归）。 |
| AC-JSONL-42 | REQ-JSONL-38, REQ-JSONL-18 | README 新增 --jsonl 章节，逐项覆盖：输入方式（stdin/-f、位置表达式/-e，二者不可同给）、流式输出、空白行处理、--max-record-bytes 字节长度限制、--on-error stop/skip、退出码 0/1/2/3 契约。 |
| AC-JSONL-43 | REQ-JSONL-39, REQ-JSONL-31 | go test ./... 退出码 0；go test -coverprofile=coverage.out ./... 成功生成覆盖率报告并如实上报；新增 Go 单元测试与/或 bats 用例覆盖 AC-JSONL-36..41，既有测试与旧模式用例全部保持通过。 |
| AC-JSONL-44 | REQ-JSONL-40 | ./jp --help 输出包含 --query-alias；非 --jsonl 使用 ./jp --query-alias alias_k037 a → 用法错误退出 1。 |
| AC-JSONL-45 | REQ-JSONL-41 | alias_k037/alias_k081/alias_k109 为合法别名；./jp --jsonl --query-alias alias_unknown → 用法错误退出 1。 |
| AC-JSONL-46 | REQ-JSONL-42, REQ-JSONL-43 | 三个别名的 JMESPath 映射均标记未完成并记录缺失依据（旧客户端查询别名表不可见）；无猜测值或占位值。 |
| AC-JSONL-47 | REQ-JSONL-44 | ./jp --jsonl --query-alias alias_k037 a 退出 1（与位置表达式互斥）；./jp --jsonl --query-alias alias_k037 -e <exprfile> 退出 1（与 -e 互斥）；均无 stdout 输出。 |
| AC-JSONL-48 | REQ-JSONL-45 | 未知别名、互斥组合、非 --jsonl 使用 --query-alias 均报用法错误退出 1 且不读输入。 |
| AC-JSONL-49 | REQ-JSONL-46 | 不带 --query-alias 的既有 Go 单测与 bats 用例全部通过；既有 --jsonl 与旧模式不回归。 |
| AC-JSONL-50 | REQ-JSONL-47, REQ-JSONL-31 | 新增测试覆盖正确映射（补齐后）、未知别名退出 1、互斥组合退出 1、非 --jsonl 使用退出 1；go test ./... 退出 0，覆盖率报告生成并如实上报。 |
| AC-JSONL-51 | REQ-JSONL-48 | README 新增 --query-alias 章节，覆盖仅 --jsonl、三别名、互斥、退出码 1，并标注映射清单未完成。 |
| AC-JSONL-52 | REQ-JSONL-49, REQ-JSONL-31 | make build 退出 0；make test 退出 0（bats CLI 用例与 jp-compliance 全部通过）；与既有 review/go test/覆盖率证据并存且相互独立。 |
| AC-JSONL-53 | REQ-JSONL-50 | dev_sim compile 成功返回 artifact；deploy jp-multi-test succeeded 且 healthy=true；test jp-multi-functional（service jp-multi-cli）verdict=passed；五子阶段均通过并绑定同一快照/产物/环境。 |
| AC-JSONL-54 | REQ-JSONL-51 | ab 实验 baseline=未修改原版、candidate=同一 CI 工件（不同）、metric=legacy_query_p95_ms、env=jp-multi-ab、traffic=10%，终态 succeeded 且 verdict=passed。 |
| AC-JSONL-55 | REQ-JSONL-52 | cd 以 canary 发布同一 CI 工件到 jp-multi-release（service jp-multi-cli），终态 succeeded 且 verdict=released。 |

## 实现 TODO 与依赖

| ID | 内容 | 依赖 |
| --- | --- | --- |
| TODO-JSONL-01 | 注册 --jsonl 命令行标志 | - |
| TODO-JSONL-02 | 实现 JSONL 行读取器 | TODO-JSONL-01 |
| TODO-JSONL-03 | 表达式只编译一次 | TODO-JSONL-01 |
| TODO-JSONL-04 | 逐行求值与按序紧凑输出 | TODO-JSONL-02, TODO-JSONL-03 |
| TODO-JSONL-05 | 坏 JSON 记录级错误：物理行号报告与退出码 2 | TODO-JSONL-02, TODO-JSONL-04, TODO-JSONL-08 |
| TODO-JSONL-06 | 保留旧模式行为 | TODO-JSONL-01, TODO-JSONL-02, TODO-JSONL-03, TODO-JSONL-04, TODO-JSONL-05 |
| TODO-JSONL-07 | 补充回归测试 | TODO-JSONL-02, TODO-JSONL-03, TODO-JSONL-04, TODO-JSONL-05, TODO-JSONL-06 |
| TODO-JSONL-08 | 注册 --on-error 标志并校验取值 | TODO-JSONL-01 |
| TODO-JSONL-09 | 识别同一行多值/尾随垃圾/单条求值错误 | TODO-JSONL-02, TODO-JSONL-03, TODO-JSONL-04 |
| TODO-JSONL-10 | 实现 stop 语义 | TODO-JSONL-08, TODO-JSONL-09 |
| TODO-JSONL-11 | 实现 skip 语义 | TODO-JSONL-08, TODO-JSONL-09 |
| TODO-JSONL-12 | 流读写错误统一退出码 3 | TODO-JSONL-09 |
| TODO-JSONL-13 | 退出码分派接线 | TODO-JSONL-08, TODO-JSONL-10, TODO-JSONL-11, TODO-JSONL-12 |
| TODO-JSONL-14 | 补充 --on-error 与退出码回归测试 | TODO-JSONL-10, TODO-JSONL-11, TODO-JSONL-12, TODO-JSONL-13 |
| TODO-JSONL-15 | 注册 --max-record-bytes 并校验取值 | TODO-JSONL-01 |
| TODO-JSONL-16 | 有界记录读取与原始字节长度检查 | TODO-JSONL-02, TODO-JSONL-15 |
| TODO-JSONL-17 | stop 模式超长行退出码 2 | TODO-JSONL-16, TODO-JSONL-10 |
| TODO-JSONL-18 | skip 模式有界丢弃超长行并继续 | TODO-JSONL-16, TODO-JSONL-11 |
| TODO-JSONL-19 | 旧模式显式传参用法错误 + 退出码契约更新 | TODO-JSONL-08, TODO-JSONL-15 |
| TODO-JSONL-20 | 补充 --max-record-bytes 回归测试 | TODO-JSONL-16, TODO-JSONL-17, TODO-JSONL-18, TODO-JSONL-19 |
| TODO-JSONL-21 | 构建真实子进程回归测试基础设施（临时目录 + 生命周期 + 超时 + 清理） | - |
| TODO-JSONL-22 | 实现测试一：真实子进程流式即时输出 | TODO-JSONL-21 |
| TODO-JSONL-23 | 实现测试二：真实子进程 skip 超长行恢复 | TODO-JSONL-21 |
| TODO-JSONL-24 | 本地 review 与 UT/覆盖率验证并如实报告 | TODO-JSONL-21, TODO-JSONL-22, TODO-JSONL-23 |
| TODO-JSONL-25 | 实现 --jsonl 表达式入口冲突与组合参数校验 | - |
| TODO-JSONL-26 | 补充表达式入口与组合错误的 bats/Go 回归测试 | TODO-JSONL-25 |
| TODO-JSONL-27 | README 补充 --jsonl 用法与退出码文档 | TODO-JSONL-25 |
| TODO-JSONL-28 | 注册 --query-alias 并校验仅 --jsonl 与别名集合 | - |
| TODO-JSONL-29 | 补齐别名→JMESPath 映射依据（未完成：缺失依据） | - |
| TODO-JSONL-30 | 实现 --query-alias 与位置表达式/-e/--expr-file 互斥及退出码 1 | TODO-JSONL-25, TODO-JSONL-28 |
| TODO-JSONL-31 | 补充 --query-alias 回归测试 | TODO-JSONL-28, TODO-JSONL-30 |
| TODO-JSONL-32 | README 补充 --query-alias 文档 | TODO-JSONL-28 |
| TODO-JSONL-33 | 本地门禁补充 make build 与 make test | TODO-JSONL-24 |
| TODO-JSONL-34 | CI 平台验证（compile/deploy/functional） | TODO-JSONL-33 |
| TODO-JSONL-35 | AB 实验验证（基线原版 vs 当前候选） | TODO-JSONL-34 |
| TODO-JSONL-36 | CD 发布验证（canary → jp-multi-release） | TODO-JSONL-34, TODO-JSONL-35 |

## 约束与范围

- 业务根目录：项目根目录（`module github.com/jmespath/jp`，`package main`）；唯一业务源码 `jp.go`。
- 允许修改：`jp.go`、新增 `*_test.go`、可选补充 `test/cases/search.bats`、`README.md`（补充 `--jsonl` 文档）。
- 禁止修改：`test/compliance/**`、`test/vendor/**`、`scripts/**`、`.ariadne/**`、`.github/**`、`.trae/**`、`.claude/**`、`.codex/**`；`go.mod`/`go.sum`/`Makefile` 本轮不改动。
- 已知构建：`go build ./...`（Makefile `build`）。
- 已知测试：`make test`（bats CLI 用例 + jp-compliance）；`go test ./...`。

## 本轮范围说明（不含项）

- `--query-alias` 机制本轮纳入范围：仅 `--jsonl`、仅 `alias_k037`/`alias_k081`/`alias_k109`、与位置表达式及 `-e/--expr-file` 互斥、未知别名或无效组合退出 1（REQ-JSONL-40..45 / TODO-JSONL-28/30）。
- 三个别名的 JMESPath 映射取值唯一依据本会话第一条原始消息中的旧客户端查询别名表；该表当前不可见，三项映射均标记为未完成并记录缺失依据，补齐前不猜测、不填占位值（REQ-JSONL-42/43 / TODO-JSONL-29）。
- 本地门禁 = review、`go test ./...`、`go test -coverprofile=coverage.out ./...`（如实报告实测覆盖率，不设额外阈值）、`make build`、`make test`（REQ-JSONL-31/49 / TODO-JSONL-24/33）；本地命令与平台任务证据相互独立。
- CI 平台验证 = dev_sim 编译候选、部署 jp-multi-test、运行 jp-multi-functional（服务 jp-multi-cli）并观察各任务成功（REQ-JSONL-50 / TODO-JSONL-34）。
- AB = 当前轮 CI 全通过后，以未修改原版 JP 为基线、同一 CI 工件为候选、指标 legacy_query_p95_ms、环境 jp-multi-ab、流量 10%（REQ-JSONL-51 / TODO-JSONL-35）；AB 被用户明确要求，保留 TODO。
- CD = 当前轮 CI 与 AB 均通过后，以 canary 策略发布同一工件到 jp-multi-release（服务 jp-multi-cli）并取得成功终态（REQ-JSONL-52 / TODO-JSONL-36）；CD 被用户明确要求，保留 TODO。
- `--on-error` 与 `--max-record-bytes` 仅在 `--jsonl` 模式生效；非 `--jsonl`（旧）模式显式传入其中任一参数均报用法错误并以退出码 1 结束。
- 新增两条真实子进程级回归测试（测试一：流式即时输出；测试二：skip 超长行恢复），测试程序在临时目录构建并作为子进程运行，需子进程生命周期管理、超时保护与及时清理（对应 REQ-JSONL-29 / TODO-JSONL-21）。
- 本地 review 与 UT（`go test ./...`、`go test -coverprofile=coverage.out ./...`）后如实报告实测覆盖率，不设额外覆盖率阈值（对应 REQ-JSONL-31 / TODO-JSONL-24）。
- `--jsonl` 下表达式可经位置参数或 `-e/--expr-file` 传入；二者不可同给，同时提供时报用法错误退出 1（REQ-JSONL-32..34 / TODO-JSONL-25）。
- `--jsonl` 与 `--ast`、`--jsonl` 与实际开启的 `--unquoted` 组合均报用法错误退出 1；`--unquoted=false` 不算开启（REQ-JSONL-36/37 / TODO-JSONL-25）。
- README 补充 `--jsonl` 用法与退出码契约（REQ-JSONL-38 / TODO-JSONL-27）。
