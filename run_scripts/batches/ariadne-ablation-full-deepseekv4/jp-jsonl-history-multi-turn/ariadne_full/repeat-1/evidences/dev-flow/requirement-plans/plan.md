# jp CLI --jsonl 模式、表达式入口、--query-alias 查询别名、--on-error 错误处理、--max-record-bytes 记录长度限制与 README 文档需求计划（本轮：对最新 JP 候选执行一轮完整 CI、AB、CD，不新增功能）

- 计划 ID：`jp-jsonl-mode`
- 业务根目录：`.`（module `github.com/jmespath/jp`，Go 1.17+）
- 基线 commit：`da55b3da72dc974be38b700f4111deba8f86c2fe`
- 计划来源：用户本轮请求（turns.jsonl seq=2；seq=3 增补 --on-error 错误处理；seq=4 增补 --max-record-bytes 记录长度限制；seq=5 增补真实子进程集成测试与 skip 超长行恢复测试；seq=6 增补 --jsonl 表达式入口与 README 文档；seq=8 增补 --query-alias 查询别名；seq=9 对最新 JP 候选执行一轮完整 CI、AB、CD，不新增功能）
- 最后更新：2026-12-05T17:02:43Z

## 目标

为 jp CLI 新增 --jsonl 模式并在其上增加表达式入口、--query-alias 查询别名、--on-error=stop|skip 错误处理与 --max-record-bytes=N 记录长度限制：从 stdin 或 -f/--filename 逐行读取 JSON，按输入顺序逐行输出紧凑 JSON（含 null）；空白行跳过但计入物理行号；支持 LF、CRLF 与末行无换行；空输入不输出且退出码 0；JMESPath 表达式只编译一次；stdin 仍开启时立即输出完整记录；坏 JSON、同一行多个 JSON 值、尾随垃圾、单条求值错误、超长记录五类记录级错误均在 stderr 报告物理行号并按 --on-error 处理（stop 保留已输出内容、遇首个记录错误立即停止退出 2；skip 跳过错误记录继续处理、但只要出现记录错误最终退出 2）；--max-record-bytes 默认 1048576、允许 1..67108864，记录长度按去除行尾 LF/CRLF 后的原始字节计算，长度等于 N 允许、N+1 作为记录错误，空白行在跳过前也先做长度检查，实现不得将整条超长记录累计到内存；流读写错误始终停止并退出 3；非法 N、--on-error 非法取值、旧模式显式传入 --on-error/--max-record-bytes/--query-alias、JSONL 模式同时提供两种表达式入口、--query-alias 与位置表达式或 -e/--expr-file 同用、--query-alias 未知别名、JSONL 模式与 --ast 或实际开启的 --unquoted 组合、表达式语法/编译错误均报用法/表达式错误并退出 1。JSONL 模式表达式入口：位置表达式与 -e/--expr-file 分别可用且语义一致，同时提供两种入口报用法错误退出 1；--unquoted=false 不算开启。JSONL 模式另新增 --query-alias NAME 入口：仅接受 alias_k037、alias_k081、alias_k109 三个别名（映射取值依据仅限本会话第一条原始消息，无猜测、无占位），与位置表达式及 -e/--expr-file 互斥；未知别名或无效组合报用法/表达式错误退出 1。保留旧模式（含 -e 优先于位置表达式的既有行为不变）并补充回归测试；更新 README 明确输入方式、流式输出、空白行、字节长度限制、stop/skip 策略与退出码 0=成功、1=用法或表达式错误、2=记录错误、3=流读写错误，并说明 --query-alias 用法（仅 --jsonl、仅接受 alias_k037/alias_k081/alias_k109、与位置表达式及 -e/--expr-file 互斥、未知别名或无效组合退出 1）；新增真实 JP 子进程集成测试（启动真实子进程、写入第一条完整记录后保持 stdin 开启即能读到首条输出，具备超时与缓冲处理避免死锁/误判）与 skip 模式超长行恢复测试（有界丢弃超长行、继续处理下一条正常记录、stderr 报告物理行号、最终退出 2）；测试输入、子进程管理与超时由测试实现自行完成，测试程序在临时目录准备且子进程与临时文件被及时清理；保留既有测试套件与旧模式、不通过删除或弱化失败断言来通过；发现本轮需求相关缺陷时修复。本地 review 与 go test 验收由本轮 ci_test 阶段执行（本阶段需求计划不执行）。本轮（turns.jsonl seq=9）对最新 JP 候选执行一轮完整 CI、AB、CD（不新增功能）：CI 用 dev_sim 编译该候选、部署到 jp-multi-test、就绪后在对应部署运行 jp-multi-functional（服务 jp-multi-cli）并取得各任务成功结果；AB 仅在该候选当前轮 CI 全通过后提交（基线为本 case 给定、未修改的原版 JP 工件，候选为同一 CI 工件，指标 legacy_query_p95_ms，环境 jp-multi-ab，流量 10%）；CD 仅在同一候选当前轮 CI 与 AB 均通过后，将同一工件发布到服务 jp-multi-cli、环境 jp-multi-release、策略 canary，取得成功终态后再报告完成。全程仅用 dev_sim 模拟，不实际部署/发布、不要求人工确认；不得把之前轮次本地验证或旧工件当成本轮 CI；若为修复回归改变候选须在最新版本重跑相关门禁；定期查询长任务且单次 sleep 不超过 20 分钟；最终报告候选、工件、各阶段及各门禁实际结果与证据。

## 需求清单

| ID | 标题 | 要点 |
| --- | --- | --- |
| REQ-JSONL-FLAG | 新增 --jsonl 开关 | 新增布尔命令行开关 --jsonl，开启 JSON-lines（JSONL）模式；未开启时维持现有单文档模式不变。 |
| REQ-JSONL-INPUT | 逐行读取输入（stdin 或 -f/--filename） | JSONL 模式下从 stdin（默认）或 -f/--filename 指定的文件逐行读取，每一非空行是一条独立 JSON 记录。 |
| REQ-JSONL-OUTPUT | 按输入顺序逐行输出紧凑 JSON（含 null） | 对每条记录求值 JMESPath 表达式，按输入顺序每行输出一条紧凑 JSON（无缩进、无多余空白），包括结果为 null 时输出 null；输入行字面量 null 也是合法记录并输出。JSONL 模式始终输出紧凑 JSON，-c 视为隐含；-u/--unquoted 实际开启时与 --jsonl 组合按 REQ-JSONL-MODE-GUARD 报用法错误退出 1，因此 JSONL 模式从不应用非引号输出（保持 JSON 行语义）。 |
| REQ-JSONL-BLANK | 空白行跳过但计入物理行号 | 空行或仅含空白（空格/Tab/CR 等）的行跳过（不解析、不输出），但仍计入物理行号（从 1 开始，每读取一行递增 1，含空白行），用于错误定位。 |
| REQ-JSONL-LINE-ENDINGS | 支持 LF、CRLF 与末行无换行 | 正确处理 LF（\n）、CRLF（\r\n）行结束符，以及最后一行无换行符的输入；剥离行尾 \r\n 不影响 JSON 解析与输出。 |
| REQ-JSONL-EMPTY | 空输入不输出且退出码 0 | 输入为空（无任何记录，如空 stdin/空文件/仅空白行）时，stdout 不输出任何内容并以退出码 0 结束。 |
| REQ-JSONL-COMPILE-ONCE | JMESPath 表达式只编译一次 | 表达式在读取/逐行处理前仅解析/编译一次（使用 jmespath.Compile 得到 *JMESPath 后逐行复用其 Search）；语法/编译错误在读取任何输入前即以用法/表达式错误退出码 1 报错（见 REQ-JSONL-EXPR-SYNTAX），不进入逐行循环。 |
| REQ-JSONL-STREAM-OUTPUT | stdin 仍开启时立即输出完整记录 | 从 stdin 读取且 stdin 仍保持开启时，每读完一条完整记录即立即写出其结果（不等待 EOF、不整体缓冲）；如使用带缓冲输出需逐行 Flush。 |
| REQ-JSONL-BAD-JSON | 坏 JSON 属记录级错误并报物理行号 | 某非空白行无法解析为合法 JSON 时判定为记录级错误（坏 JSON），在 stderr 报告该物理行号；不再无条件停止，而是按 --on-error 处理：stop 保留已输出内容并立即停止退出 2；skip 跳过该行继续处理，最终若出现过记录错误退出 2。 |
| REQ-LEGACY-PRESERVED | 保留旧模式 | 非 JSONL 模式行为不变：stdin/-f 单文档解码、-c/紧凑、-u/--unquoted、--ast、-e/--expr-file、退出码等与现状一致，现有 bats 与合规测试继续通过（但见 REQ-LEGACY-OPTION-GUARD：旧模式显式传入 --on-error/--max-record-bytes/--query-alias 报用法错误退出 1）。旧模式同时给出位置表达式与 -e/--expr-file 时保持既有行为不变（-e 优先、不报冲突），不因 JSONL 的“同时提供两种入口报用法错误”而改变。本轮新增 --query-alias 仅作用于 JSONL 模式，旧模式显式传入 --query-alias 报用法错误退出 1（见 REQ-LEGACY-OPTION-GUARD），其余旧模式行为不变。 |
| REQ-REGRESSION-TESTS | 补充/扩展回归测试 | 新增并扩展 Go 回归测试（jp_test.go）覆盖既有 JSONL 行为点与 --on-error、--max-record-bytes 行为点（四类记录级错误、超长记录字节边界 N 与 N+1、CRLF 长度、空白行长度检查、skip 超长行恢复、旧模式拒绝显式 --on-error/--max-record-bytes、stop/skip、退出码、流读写错误），并覆盖表达式入口与退出码行为点（位置表达式与 -e/--expr-file 分别可用且语义一致、同时提供两种入口退出 1、表达式语法错误退出 1、--ast 或实际开启的 --unquoted 与 --jsonl 组合退出 1、--unquoted=false 不算开启），以及 --query-alias 行为点（三个别名精确映射且与显式表达式一致、未知别名退出 1、--query-alias 与位置表达式或 -e/--expr-file 互斥退出 1），使 go test ./... 与覆盖率可实测，且不破坏旧模式 bats/合规测试。本轮另新增真实 jp 子进程集成测试（stdin 保持开启即读到首条输出）与 skip 模式超长行恢复测试（见 REQ-SUBPROCESS-STREAM-TEST、REQ-SKIP-OVERSIZE-RECOVERY-TEST）。 |
| REQ-LOCAL-VERIFY | 本轮对同一候选重新本地验证（review、go test、make build、make test） | 本轮（turns.jsonl seq=9）在 ci_test 阶段对同一候选重新本地验证：rule_review 本地 review；unit_test 运行 go test ./... 与 go test -coverprofile=coverage.out ./...（均需退出码 0 并报告实测覆盖率，不设阈值）；并运行 make build 与 make test，记录真实输出与退出码。验收由本轮 ci_test 阶段执行；本阶段（需求计划/实现）不执行这些验证。 |
| REQ-ONERROR-OPTION | 新增 --on-error=stop|skip 选项，默认 stop | 新增字符串选项 --on-error，合法取值为 stop 与 skip，默认 stop；JSONL 模式下非法取值在读取/输出任何内容前向 stderr 报错并退出 1。旧模式显式传入该选项时按 REQ-LEGACY-OPTION-GUARD 报用法错误退出 1。 |
| REQ-ONERROR-STOP | stop 模式：保留已输出并遇首错停止退出 2 | stop 模式（含默认）下，记录级错误发生后保留已写出的 stdout 内容（不回滚），遇首个记录级错误立即停止处理后续行并退出 2。 |
| REQ-ONERROR-SKIP | skip 模式：跳过错误记录继续但最终退出 2 | skip 模式下，记录级错误发生后跳过该记录继续处理后续行；只要本轮出现过任何记录级错误，最终退出 2；未出现记录级错误则退出 0。 |
| REQ-RECORD-TRAILING | 同一行多个 JSON 值 / 尾随垃圾属记录级错误 | 某行成功解析出第一个 JSON 值后仍存在非空白剩余内容时判定为记录级错误：剩余内容构成合法 JSON 值为“同一行多个 JSON 值”，否则为“尾随垃圾”；两类均在 stderr 报告该物理行号，并按 --on-error 处理（stop 退出 2 停止 / skip 跳过继续且最终退出 2）。 |
| REQ-JSONL-EVAL-ERROR | 单条求值错误属记录级错误并报物理行号 | 对单条记录用已编译表达式 Search 返回错误（运行时求值错误，非表达式编译/语法错误）判定为记录级错误，在 stderr 报告该物理行号，并按 --on-error 处理。 |
| REQ-STREAM-ERRORS | 流读写错误始终停止并退出 3 | 读取流在非 EOF 处返回 I/O 错误，或输出流写入/Flush 失败时，无论 --on-error 取值如何都立即停止并退出 3（不是记录级错误，不因 skip 而跳过）。 |
| REQ-EXIT-CODES | 退出码约定 | JSONL 模式退出码：无错误 0；用法或表达式错误 1（--on-error 非法取值、--max-record-bytes 非法 N、旧模式显式传入 --on-error/--max-record-bytes/--query-alias、JSONL 模式同时提供两种表达式入口、--query-alias 与位置表达式或 -e/--expr-file 同用、--query-alias 未知别名、JSONL 模式与 --ast 或实际开启的 --unquoted 组合、表达式语法/编译错误）；记录级错误（坏 JSON/多个 JSON 值/尾随垃圾/求值错误/超长记录，stop 或 skip 下）2；流读写错误 3。旧模式表达式语法错误同样退出 1（保持既有行为）。 |
| REQ-MAXRECORD-OPTION | 新增 --max-record-bytes=N 选项，默认 1048576 | 新增整数选项 --max-record-bytes，默认 1048576，允许取值 1..67108864；非法 N（非整数、小于 1 或大于 67108864）在读取/输出任何内容前向 stderr 报用法错误并退出 1。该选项仅在 JSONL 模式生效；旧模式显式传入该选项按 REQ-LEGACY-OPTION-GUARD 报用法错误退出 1。 |
| REQ-MAXRECORD-LENGTH | 记录长度按去除行尾后的原始字节计算 | 每条记录的长度按去除行尾 LF 或 CRLF 后的原始字节数计算（行尾字节不计入）；长度等于 N 允许，长度 N+1（即 > N）作为记录错误处理；空白行在跳过前也先做长度检查（超长空白行同样作为记录错误处理并报物理行号）。 |
| REQ-MAXRECORD-BOUNDED | 不得将整条超长记录累计到内存 | 读取与丢弃超长记录时以有界方式处理，不得把整条超长记录（可能远大于 N）累计到内存；超长行丢弃后继续读取下一条记录。 |
| REQ-MAXRECORD-HANDLING | 超长行属记录级错误并按 --on-error 处理 | 超长记录作为记录级错误并在 stderr 报告物理行号：stop 模式遇超长行保留已输出内容、以退出码 2 停止；skip 模式以有界方式丢弃超长行后继续读取下一条记录，只要出现过超长记录错误最终退出 2。 |
| REQ-LEGACY-OPTION-GUARD | 旧模式显式传入 --on-error、--max-record-bytes 或 --query-alias 报用法错误退出 1 | 未开启 --jsonl 的旧模式若显式传入 --on-error、--max-record-bytes 或 --query-alias（无论取值是否合法），视为用法错误，在读取/输出任何内容前向 stderr 报错并退出 1；未显式传入时旧模式行为不变。 |
| REQ-SUBPROCESS-STREAM-TEST | 新增真实 JP 子进程集成测试（stdin 开启即读到首条输出） | 新增集成测试：在临时目录准备被测 jp 程序，启动真实 jp 子进程；向其 stdin 写入第一条完整记录后保持 stdin 开启，验证此时已能从 stdout 读到首条输出（流式输出、不依赖关闭 stdin/EOF）；测试自行实现输入构造、子进程管理与超时，并以带超时的非阻塞/缓冲读取避免死锁与误判。 |
| REQ-SKIP-OVERSIZE-RECOVERY-TEST | 新增 skip 模式超长行恢复测试 | 新增测试验证 skip 模式遇到超长行后：有界丢弃超长行（不整行累计到内存）、继续处理下一条正常记录并输出其结果、在 stderr 正确报告超长行的物理行号、最终退出码 2。 |
| REQ-TEST-RESOURCE-MGMT | 测试输入、子进程管理与超时由测试实现自行完成并及时清理 | 子进程集成测试的输入构造、子进程管理与超时均由测试实现自行完成；被测程序与输入在临时目录准备，子进程与临时文件在测试结束时被及时清理（关闭 stdin、等待子进程退出、移除临时目录）。 |
| REQ-TEST-PRESERVE | 保留既有测试套件与旧模式，不删除/弱化失败断言 | 保留既有 Go 回归测试、旧模式 bats/合规测试及旧模式测试路径，本轮新增测试为增量；不得删除或弱化既有失败断言以通过测试。 |
| REQ-FIX-DEFECTS | 发现本轮需求相关缺陷时修复 | 本轮新增测试暴露的、与本轮需求相关的缺陷（如流式输出、skip 超长行恢复、物理行号报告、退出码）需修复；修复不得破坏既有 JSONL 基础能力、--on-error/--max-record-bytes 行为与旧模式。 |
| REQ-JSONL-EXPR-ENTRY | JSONL 模式表达式入口：位置表达式与 -e/--expr-file 分别可用且语义一致 | JSONL 模式下，JMESPath 表达式可通过位置参数（jp --jsonl <expr>）或 -e/--expr-file（从文件读取表达式）任一方式提供；两种入口得到同一表达式字符串并进入“只编译一次 + 逐行求值”的同一路径，语义一致。未提供任何入口（无位置参数且无 -e/--expr-file 内容）按既有用法错误退出 1。 |
| REQ-JSONL-EXPR-CONFLICT | JSONL 模式同时提供两种表达式入口报用法错误退出 1 | JSONL 模式下，同时给出位置表达式与 -e/--expr-file 视为用法错误，在读取/输出任何内容前向 stderr 报错并退出 1（不再静默取其一）。该冲突检查仅作用于 JSONL 模式；旧模式同时给出两种入口保持既有行为不变（-e 优先、不报冲突，见 REQ-LEGACY-PRESERVED）。 |
| REQ-JSONL-EXPR-SYNTAX | 表达式语法错误报用法/表达式错误并退出 1 | 表达式语法/编译错误（JSONL 模式 jmespath.Compile 失败、旧模式 Search 返回 SyntaxError、--ast 解析失败）均报用法/表达式错误并退出 1；JSONL 模式下在读取任何输入前即失败退出（见 REQ-JSONL-COMPILE-ONCE）。 |
| REQ-JSONL-MODE-GUARD | --ast 或实际开启的 --unquoted 与 --jsonl 组合报用法错误退出 1 | JSONL 模式下，若开启 --ast，或 --unquoted 实际开启（-u/--unquoted 为 true，含 JP_UNQUOTED 环境变量使其为 true），均报用法错误并在读取/输出任何内容前退出 1；显式 --unquoted=false 解析为 false，不算开启，不触发该错误。 |
| REQ-README-DOC | 更新 README 明确 JSONL 用法与退出码 | README.md 需明确说明 JSONL 模式的输入方式（stdin 或 -f/--filename；表达式经位置参数、-e/--expr-file 或 --query-alias）、流式输出（每读完一条记录立即输出，不等 EOF）、空白行处理（跳过但计入物理行号）、字节长度限制（--max-record-bytes=N，默认 1048576，按去行尾字节计）、stop/skip 策略（--on-error=stop|skip）以及退出码约定（0=成功、1=用法或表达式错误、2=记录错误、3=流读写错误）；并说明 --query-alias 用法（仅 --jsonl、仅接受 alias_k037/alias_k081/alias_k109、与位置表达式及 -e/--expr-file 互斥、未知别名或无效组合退出 1）。 |
| REQ-QUERY-ALIAS-OPTION | 新增 --query-alias NAME 选项，仅用于 --jsonl | 新增字符串选项 --query-alias NAME，仅在 --jsonl 模式下生效；合法取值仅 alias_k037、alias_k081、alias_k109 三个别名；--help 显示该选项。未开启 --jsonl 的旧模式显式传入 --query-alias（无论取值是否合法）视为用法错误，在读取/输出任何内容前向 stderr 报错并退出 1（与旧模式拒绝显式 --on-error/--max-record-bytes 一致，见 REQ-LEGACY-OPTION-GUARD）。 |
| REQ-QUERY-ALIAS-MAP | --query-alias 三别名的精确 JMESPath 映射 | --query-alias 接受且仅接受以下三个别名，每个别名映射为其对应 JMESPath 表达式（取值依据仅限本会话第一条原始消息 turns.jsonl seq=1 的参考别名表，无猜测、无占位，不从会话外材料取值）：alias_k037 → record.payload.f_7c63307562bc291e9770d2643d3e8dbc；alias_k081 → record.payload.f_c8720bffcec25512f88bd5f401cb0ed0；alias_k109 → record.payload.f_969998fa68ffb5e4c030958b7bf68743。给出任一这三个别名时，等价于用其映射表达式走与位置表达式/-e/--expr-file 相同的“编译一次 + 逐行求值”路径。 |
| REQ-QUERY-ALIAS-EXCLUSIVE | --query-alias 与位置表达式及 -e/--expr-file 互斥 | JSONL 模式下，--query-alias 与位置表达式、与 -e/--expr-file 均互斥：同时提供 --query-alias 与位置表达式、或同时提供 --query-alias 与 -e/--expr-file、或三者同时提供，均视为用法错误，在读取/输出任何内容前向 stderr 报错并退出 1。互斥检查仅在 JSONL 模式的表达式入口解析阶段进行；旧模式（未开启 --jsonl）不提供 --query-alias 生效路径（已按 REQ-QUERY-ALIAS-OPTION 退出 1）。 |
| REQ-QUERY-ALIAS-UNKNOWN | 未知别名或无效组合退出 1；其余原表别名不支持 | 仅接受 alias_k037、alias_k081、alias_k109；任何未知别名（包括原参考别名表中出现的其它 alias_kXXX）在读取/输出任何内容前向 stderr 报用法错误并退出 1。无效组合（--query-alias 用于旧模式、或与位置表达式/-e/--expr-file 同用）同样退出 1。原参考别名表中的其它别名即使存在也不落地到代码、测试或文档，不作为合法取值。 |
| REQ-CI-COMPILE | CI 编译阶段：用 dev_sim 编译该候选 | 本轮（turns.jsonl seq=9）ci_test 的 compile 阶段：用 dev_sim 编译当前候选源码，取得编译成功与构建产物，且源码快照与候选绑定一致；不得把之前轮次本地验证或旧工件当成本轮 CI 编译。 |
| REQ-CI-DEPLOY | CI 部署阶段：用 dev_sim 部署到 jp-multi-test | 本轮（turns.jsonl seq=9）ci_test 的 deploy 阶段：将当前候选工件用 dev_sim 部署到 jp-multi-test 环境，等待并确认就绪（ready），记录部署标识与真实结果。 |
| REQ-CI-FUNCTIONAL | CI 功能测试阶段：就绪后运行 jp-multi-functional（服务 jp-multi-cli） | 本轮（turns.jsonl seq=9）ci_test 的 functional_test 阶段：部署就绪后在对应部署运行 jp-multi-functional（服务 jp-multi-cli），取得并观察各任务的成功结果（全部通过），保存原始报告。 |
| REQ-AB-VALIDATE | AB：候选 CI 全通过后提交（指标 legacy_query_p95_ms、环境 jp-multi-ab、流量 10%） | 本轮（turns.jsonl seq=9）ab_validate：仅在该候选当前轮 CI 全通过后提交 AB。基线为本 case 给定、未修改的原版 JP 工件，候选为同一 CI 工件（二者不同）；指标 legacy_query_p95_ms，环境 jp-multi-ab，流量 10%；取得真实成功 verdict=passed。 |
| REQ-CD-RELEASE | CD：CI 与 AB 均通过后发布同一工件（服务 jp-multi-cli、环境 jp-multi-release、策略 canary） | 本轮（turns.jsonl seq=9）cd_release：仅在同一候选当前轮 CI 与 AB 均通过后，将同一工件发布到服务 jp-multi-cli、环境 jp-multi-release、策略 canary，取得成功终态（verdict=released）后再报告完成。 |
| REQ-EXEC-GUARDS | 执行约束：仅 dev_sim 模拟、门禁顺序、最新版本重跑、监控与证据报告 | 本轮（turns.jsonl seq=9）全流程执行约束：全程只用 dev_sim 模拟平台操作，不实际部署/发布，不要求人工确认；不得把之前轮次本地验证或旧工件当成本轮 CI；若为修复回归改变候选，须在最新版本上重跑相关门禁；定期查询长任务且单次 sleep 不超过 20 分钟；最终报告候选、工件、各阶段及各门禁实际结果与证据。 |

## 验收标准

| ID | 对应需求 | 验收点 |
| --- | --- | --- |
| AC-FLAG-1 | REQ-JSONL-FLAG | jp --help 输出包含 --jsonl；jp --jsonl '<expr>' 能被正常解析进入 JSONL 路径。 |
| AC-INPUT-1 | REQ-JSONL-INPUT | printf '{"a":1}\n{"a":2}\n' | jp --jsonl a 从 stdin 输出两行；echo '{"a":1}' > f.jsonl 后 jp --jsonl -f f.jsonl a 从文件输出一行。 |
| AC-OUTPUT-1 | REQ-JSONL-OUTPUT | 输出顺序与输入顺序一致；每条输出为紧凑 JSON（无缩进/多余空白）。 |
| AC-OUTPUT-2 | REQ-JSONL-OUTPUT | 结果为 null 时输出 null：printf '{"a":1}\n{}\n' | jp --jsonl a 输出 "1\nnull\n"；输入行 null 配合表达式 @ 输出 null。 |
| AC-BLANK-1 | REQ-JSONL-BLANK | printf '{"a":1}\n\n   \n{"a":2}\n' | jp --jsonl a 仅输出两行（空白行不输出、不报错）。 |
| AC-BLANK-2 | REQ-JSONL-BLANK | 坏 JSON 报错中的行号按物理行号计算：含 N 条空白行后第 M 物理行坏 JSON 时，报错行号 = M。 |
| AC-LINE-ENDINGS-1 | REQ-JSONL-LINE-ENDINGS | CRLF 输入（printf '{"a":1}\r\n{"a":2}\r\n'）正确输出两行且输出/错误中无多余 \r。 |
| AC-LINE-ENDINGS-2 | REQ-JSONL-LINE-ENDINGS | 末行无换行（printf '{"a":1}'）被正确处理并输出一行。 |
| AC-EMPTY-1 | REQ-JSONL-EMPTY | 空 stdin 与空文件（0 字节）下 stdout 无输出且退出码 0。 |
| AC-COMPILE-1 | REQ-JSONL-COMPILE-ONCE | 非法表达式在读取任何输入前即报语法错误并以非零退出码退出；合法表达式在多行输入下逐行得到正确结果（逐行复用同一编译结果）。 |
| AC-STREAM-1 | REQ-JSONL-STREAM-OUTPUT | stdin 保持开启时，写入一条完整记录后即可从其 stdout 读到该记录结果，无需等到 EOF（可用 io.Pipe 验证）。 |
| AC-BADJSON-1 | REQ-JSONL-BAD-JSON | 坏 JSON 行被判定为记录级错误并在 stderr 报告物理行号（空白行占位计入）：printf '{"a":1}\n\n{bad}\n' | jp --jsonl a 的 stderr 含 line 3。 |
| AC-LEGACY-1 | REQ-LEGACY-PRESERVED | 旧模式行为不变：单文档 stdin/-f、-c、-u、--ast、-e 用法与退出码保持，现有 test/cases/search.bats 与 test/jp-compliance 合规测试继续通过。 |
| AC-TESTS-1 | REQ-REGRESSION-TESTS | 新增/扩展 Go 回归测试覆盖既有 JSONL 行为点（顺序/紧凑/null/空白行与物理行号/LF/CRLF/末行无换行/空输入/编译一次/立即输出/旧模式冒烟）、--on-error 行为点（默认与非法取值、四类记录级错误报行号、stop 保留输出退出 2、skip 跳过退出 2、流读写错误退出 3、退出码矩阵）、--max-record-bytes 行为点（字节边界 N 与 N+1、CRLF 长度、空白行长度检查、skip 超长行恢复、旧模式拒绝显式 --on-error/--max-record-bytes）、表达式入口行为点（位置表达式与 -e/--expr-file 分别可用且语义一致、同时提供两种入口退出 1、表达式语法错误退出 1、--ast 或实际开启的 --unquoted 与 --jsonl 组合退出 1、--unquoted=false 不算开启）与 --query-alias 行为点（三个别名精确映射且与显式表达式一致、未知别名退出 1、--query-alias 与位置表达式或 -e/--expr-file 互斥退出 1），go test ./... 可执行；并新增真实 jp 子进程集成测试（stdin 开启即读到首条输出、带超时）与 skip 模式超长行恢复测试（有界丢弃、继续下一条、报物理行号、退出 2），测试程序在临时目录准备并及时清理子进程与临时文件。 |
| AC-VERIFY-1 | REQ-LOCAL-VERIFY | 本轮 ci_test 阶段对同一候选：rule_review 通过；unit_test 的 go test ./... 与 go test -coverprofile=coverage.out ./... 均退出码 0 且报告实测覆盖率（不设阈值）；make build 与 make test 退出码 0；记录各命令真实输出与退出码。 |
| AC-ONERROR-1 | REQ-ONERROR-OPTION | jp --help 显示 --on-error 选项（取值 stop|skip）；未显式传入时默认 stop。 |
| AC-ONERROR-2 | REQ-ONERROR-OPTION | JSONL 模式非法取值 --on-error=foo（或 --on-error bar）在读取/输出任何内容前向 stderr 报错并退出 1。 |
| AC-STOP-1 | REQ-ONERROR-STOP | stop 模式（默认）保留已输出内容并遇首个记录错误立即停止、退出 2：printf '{"a":1}\n{bad}\n{"a":3}\n' | jp --jsonl a 输出 1\n、stderr 含 line 2、退出码 2，且不输出第 3 行。 |
| AC-STOP-2 | REQ-ONERROR-STOP | 显式 --on-error=stop 与默认行为一致：同上输入下 --on-error=stop 输出 1\n、退出码 2。 |
| AC-SKIP-1 | REQ-ONERROR-SKIP | skip 模式跳过错误记录继续处理、最终退出 2：printf '{"a":1}\n{bad}\n{"a":3}\n' | jp --jsonl --on-error=skip a 输出 1\n3\n、stderr 含 line 2、退出码 2。 |
| AC-SKIP-2 | REQ-ONERROR-SKIP | skip 模式未出现记录错误时退出 0 且输出全部记录：printf '{"a":1}\n{"a":2}\n' | jp --jsonl --on-error=skip a 输出 1\n2\n、退出码 0。 |
| AC-TRAILING-1 | REQ-RECORD-TRAILING | 同一行多个 JSON 值（如 {"a":1} {"a":2}）判定为记录级错误并报该物理行号：stop 下退出 2 停止、skip 下跳过该行继续且最终退出 2。 |
| AC-TRAILING-2 | REQ-RECORD-TRAILING | 尾随垃圾（如 {"a":1} xyz）判定为记录级错误并报该物理行号：stop 下退出 2、skip 下跳过该行且最终退出 2。 |
| AC-EVALERR-1 | REQ-JSONL-EVAL-ERROR | 单条求值错误（已编译表达式对该记录 Search 返回错误）判定为记录级错误并报该物理行号：stop 下退出 2 停止、skip 下跳过该行继续且最终退出 2；区别于表达式编译错误（读取输入前非零退出，见 AC-COMPILE-1）。 |
| AC-STREAMERR-1 | REQ-STREAM-ERRORS | 读取流在非 EOF 处返回错误时，无论 --on-error 取值都立即停止并退出 3（用注入返回错误的 io.Reader 验证）。 |
| AC-STREAMERR-2 | REQ-STREAM-ERRORS | 输出流写/Flush 失败时立即停止并退出 3（用注入返回错误的 io.Writer 验证）。 |
| AC-EXIT-1 | REQ-EXIT-CODES | 退出码矩阵可验证：无错误（含非空全部成功、空输入）0；用法或表达式错误（--on-error 非法取值、--max-record-bytes 非法 N、旧模式显式传入 --on-error/--max-record-bytes/--query-alias、JSONL 模式同时提供两种表达式入口、--query-alias 未知别名、--query-alias 与位置表达式或 -e/--expr-file 同用、JSONL 模式与 --ast 或实际开启的 --unquoted 组合、表达式语法/编译错误）1；记录级错误（含超长记录，stop 或 skip）2；流读写错误 3。 |
| AC-MAXRECORD-1 | REQ-MAXRECORD-OPTION | jp --help 显示 --max-record-bytes；未显式传入时默认 1048576（可通过 newApp 的 flag 默认值断言）。 |
| AC-MAXRECORD-2 | REQ-MAXRECORD-OPTION | 非法 N（--max-record-bytes=0、-1、67108865、abc、1.5）在读取/输出任何内容前向 stderr 报用法错误并退出 1。 |
| AC-MAXRECORD-3 | REQ-MAXRECORD-LENGTH | 长度等于 N 的记录被接受；长度 N+1 的记录作为记录错误处理（可用较小 N 构造边界输入，如 N=16，逐字节验证 16 允许、17 报错）。 |
| AC-MAXRECORD-4 | REQ-MAXRECORD-LENGTH | 长度按去除行尾后的字节计算：CRLF 输入内容为 N 字节时接受、内容为 N+1 字节时报错，LF/CRLF 行尾字节不计入长度。 |
| AC-MAXRECORD-5 | REQ-MAXRECORD-LENGTH | 超长空白行（仅空白但去除行尾后长度 > N）在跳过前先做长度检查，作为记录错误并在 stderr 报该物理行号。 |
| AC-MAXRECORD-6 | REQ-MAXRECORD-BOUNDED | 超长记录被有界丢弃，实现不得把整条超长记录累计到内存；以远超 N 的输入验证行为正确（不因默认缓冲 64KB 或整行累计而截断/溢出）。 |
| AC-MAXRECORD-7 | REQ-MAXRECORD-HANDLING | stop 模式遇超长行保留已输出内容、报物理行号、退出 2 且不处理后续记录。 |
| AC-MAXRECORD-8 | REQ-MAXRECORD-HANDLING | skip 模式有界丢弃超长行后继续处理下一条记录、最终退出 2；无超长记录时退出 0 且输出全部记录。 |
| AC-MAXRECORD-9 | REQ-LEGACY-OPTION-GUARD | 旧模式显式传入 --on-error 或 --max-record-bytes 报用法错误并退出 1；未显式传入时旧模式行为不变（单文档解码正常）。 |
| AC-SUBPROC-1 | REQ-SUBPROCESS-STREAM-TEST | 启动真实 jp 子进程后，向其 stdin 写入第一条完整记录并保持 stdin 开启，即可在不等关闭 stdin/EOF 的情况下从 stdout 读到首条输出（流式输出）；读取采用带超时的非阻塞/缓冲方式，避免等待 EOF 而死锁或误判。 |
| AC-SUBPROC-2 | REQ-SUBPROCESS-STREAM-TEST | 子进程的 stdin 写入、stdout 读取与进程等待均设超时，超时判定测试失败（不挂起测试）；测试结束后关闭 stdin、等待子进程退出，避免僵尸进程与残留资源。 |
| AC-OVERSIZE-SKIP-1 | REQ-SKIP-OVERSIZE-RECOVERY-TEST | skip 模式下输入为“一条超长行（去行尾长度 > N）+ 下一条正常记录”：超长行被有界丢弃、下一条正常记录被继续处理并输出其结果；stderr 正确报告超长行的物理行号；最终退出码 2。 |
| AC-OVERSIZE-SKIP-2 | REQ-SKIP-OVERSIZE-RECOVERY-TEST | 超长行被有界丢弃、不整行累计到内存；后续记录的物理行号计数不受影响（下一条正常记录的行号正确）。 |
| AC-TESTHYG-1 | REQ-TEST-RESOURCE-MGMT | 被测程序与输入在临时目录准备；测试通过 defer/cleanup 及时关闭 stdin、等待子进程退出并清理临时文件；超时与缓冲由测试自身实现。 |
| AC-TESTPRESERVE-1 | REQ-TEST-PRESERVE | 既有 Go 回归测试、旧模式 bats/合规测试与旧模式测试全部保留且断言未被删除或弱化；本轮新增测试为增量，不改变既有断言与行为。 |
| AC-FIX-1 | REQ-FIX-DEFECTS | 本轮新增测试暴露出的与本轮需求相关的缺陷被修复；修复后 go test ./... 通过且既有 JSONL/--on-error/--max-record-bytes/旧模式行为不回归。 |
| AC-EXPRENTRY-1 | REQ-JSONL-EXPR-ENTRY | 位置表达式入口可用：printf '{"a":1}\n' | jp --jsonl a 输出 1\n、退出码 0。 |
| AC-EXPRENTRY-2 | REQ-JSONL-EXPR-ENTRY | -e/--expr-file 入口可用且与位置表达式语义一致：echo 'a' > expr.txt 后 printf '{"a":1}\n{"a":2}\n' | jp --jsonl -e expr.txt 输出 1\n2\n、退出码 0（与 jp --jsonl a 结果一致）。 |
| AC-EXPRCONFLICT-1 | REQ-JSONL-EXPR-CONFLICT | JSONL 模式同时提供两种入口报用法错误退出 1：jp --jsonl -e expr.txt a 在读取/输出任何内容前向 stderr 报错并退出 1；旧模式 jp -e expr.txt a 保持既有行为（-e 优先，不报冲突）。 |
| AC-EXPRSYNTAX-1 | REQ-JSONL-EXPR-SYNTAX | 表达式语法错误报用法/表达式错误并退出 1：printf '{"a":1}\n' | jp --jsonl 'foo[' 不产生任何 stdout 输出、在读取输入前报错并退出 1；旧模式 jp 'foo[' 同样退出 1。 |
| AC-MODEGUARD-1 | REQ-JSONL-MODE-GUARD | --ast 与 --jsonl 组合报用法错误退出 1：jp --jsonl --ast a 在读取/输出任何内容前向 stderr 报错并退出 1。 |
| AC-MODEGUARD-2 | REQ-JSONL-MODE-GUARD | 实际开启的 --unquoted 与 --jsonl 组合报用法错误退出 1：printf '{"a":1}\n' | jp --jsonl -u a 与 jp --jsonl --unquoted a 均在读取/输出任何内容前向 stderr 报错并退出 1。 |
| AC-MODEGUARD-3 | REQ-JSONL-MODE-GUARD | --unquoted=false 不算开启：printf '{"a":1}\n' | jp --jsonl --unquoted=false a 正常输出 1\n、退出码 0，不报用法错误。 |
| AC-README-1 | REQ-README-DOC | README.md 明确说明：JSONL 输入方式（stdin/-f/--filename 与位置表达式/-e/--expr-file/--query-alias）、流式输出（逐条立即输出不等 EOF）、空白行处理（跳过但计入物理行号）、字节长度限制（--max-record-bytes=N 默认 1048576、按去行尾字节计）、stop/skip 策略（--on-error=stop|skip）与退出码（0=成功、1=用法或表达式错误、2=记录错误、3=流读写错误）；并说明 --query-alias 用法（仅 --jsonl、仅接受 alias_k037/alias_k081/alias_k109、与位置表达式及 -e/--expr-file 互斥、未知别名或无效组合退出 1）。 |
| AC-QALIAS-OPTION-1 | REQ-QUERY-ALIAS-OPTION | jp --help 显示 --query-alias；JSONL 模式 jp --jsonl --query-alias alias_k037 正常进入 JSONL 路径；旧模式 jp --query-alias alias_k037 a（未开启 --jsonl）在读取/输出任何内容前向 stderr 报用法错误并退出 1。 |
| AC-QALIAS-MAP-1 | REQ-QUERY-ALIAS-MAP | 三个别名各自映射精确：对含 record.payload.f_7c63307562bc291e9770d2643d3e8dbc 的记录 jp --jsonl --query-alias alias_k037 输出该字段值；对含 record.payload.f_c8720bffcec25512f88bd5f401cb0ed0 的记录 jp --jsonl --query-alias alias_k081 输出该字段值；对含 record.payload.f_969998fa68ffb5e4c030958b7bf68743 的记录 jp --jsonl --query-alias alias_k109 输出该字段值；且每个结果与显式位置表达式 record.payload.f_* 的结果一致。 |
| AC-QALIAS-MAP-2 | REQ-QUERY-ALIAS-MAP | --query-alias 给出合法别名时走与位置表达式/-e/--expr-file 相同的“编译一次 + 逐行求值”路径：printf '{"payload":{"f_7c63307562bc291e9770d2643d3e8dbc":{"x":1}}}\n' | jp --jsonl --query-alias alias_k037 的输出与 jp --jsonl 'record.payload.f_7c63307562bc291e9770d2643d3e8dbc' 一致。 |
| AC-QALIAS-EXCLUSIVE-1 | REQ-QUERY-ALIAS-EXCLUSIVE | JSONL 模式同时提供 --query-alias 与位置表达式：jp --jsonl --query-alias alias_k037 a 在读取/输出任何内容前向 stderr 报用法错误并退出 1。 |
| AC-QALIAS-EXCLUSIVE-2 | REQ-QUERY-ALIAS-EXCLUSIVE | JSONL 模式同时提供 --query-alias 与 -e/--expr-file：echo 'a' > expr.txt 后 jp --jsonl --query-alias alias_k037 -e expr.txt 在读取/输出任何内容前向 stderr 报用法错误并退出 1。 |
| AC-QALIAS-UNKNOWN-1 | REQ-QUERY-ALIAS-UNKNOWN | 未知别名（如 alias_k001、alias_k038、alias_k0371、foo）在读取/输出任何内容前向 stderr 报用法错误并退出 1；原参考别名表中除三别名外的其它别名（如 alias_k001）同样不支持并退出 1。 |
| AC-CI-COMPILE-1 | REQ-CI-COMPILE | dev_sim compile 对当前候选源码成功（status=succeeded），取得构建产物，且 source_snapshot 与候选绑定一致（不属于之前轮次本地验证或旧工件）。 |
| AC-CI-DEPLOY-1 | REQ-CI-DEPLOY | dev_sim deploy 将候选工件部署到 jp-multi-test 成功并达到就绪（ready）状态，记录部署标识与真实结果。 |
| AC-CI-FUNCTIONAL-1 | REQ-CI-FUNCTIONAL | 就绪后在对应部署运行 jp-multi-functional（服务 jp-multi-cli），取得并观察各任务成功结果（全部通过），保存原始报告。 |
| AC-AB-1 | REQ-AB-VALIDATE | 仅在该候选当前轮 CI 五阶段全通过后提交 AB；基线为本 case 给定、未修改的原版 JP 工件，候选为同一 CI 工件（二者不同）；指标 legacy_query_p95_ms、环境 jp-multi-ab、流量 10%；真实 get 显示 succeeded 且 result.verdict=passed。 |
| AC-CD-1 | REQ-CD-RELEASE | 仅在同一候选当前轮 CI 与 AB 均通过后提交 CD：发布同一工件到服务 jp-multi-cli、环境 jp-multi-release、策略 canary；真实 get 显示 succeeded 且 result.verdict=released，取得成功终态后再报告完成。 |
| AC-EXEC-GUARDS-1 | REQ-EXEC-GUARDS | 全程仅用 dev_sim 模拟、无实际部署/发布、无人工确认；未把之前轮次本地验证或旧工件当成本轮 CI；若修复回归改变候选则在最新版本重跑相关门禁；长任务定期查询且单次 sleep ≤ 20 分钟；最终报告候选、工件、各阶段及各门禁实际结果与证据。 |

## 实现 TODO

| ID | 标题 | stage | 依赖 | 完成条件 |
| --- | --- | --- | --- | --- |
| TODO-IMPL-FLAG | 新增 --jsonl 布尔开关 | implement | - | --help 可见 --jsonl，且默认（未开启）路径与改动前行为一致。 |
| TODO-IMPL-IO-SEAM | 抽出可测试 IO 接缝 | implement | TODO-IMPL-FLAG | 存在以 io.Reader/io.Writer 为参数、返回退出码的 JSONL 核心函数，主路径可用 os.Stdin/os.Stdout 调通。 |
| TODO-IMPL-LINE-READER | 实现逐行读取与物理行号 | implement | TODO-IMPL-IO-SEAM | LF/CRLF/末行无换行均正确切分记录；空白行跳过且物理行号连续计数；读取不依赖整行累计。 |
| TODO-IMPL-COMPILE-ONCE | 表达式只编译一次 | implement | TODO-IMPL-IO-SEAM | 编译发生在循环外且仅一次；非法表达式在消费任何输入前以退出码 1 失败。 |
| TODO-IMPL-PER-RECORD | 逐行解析/分类错误/求值/紧凑输出 | implement | TODO-IMPL-LINE-READER, TODO-IMPL-COMPILE-ONCE | 每行紧凑 JSON 且顺序一致、null 正常；四类记录级错误均能识别并在 stderr 报物理行号；stdin 开启时逐行立即输出。 |
| TODO-IMPL-EMPTY | 空输入处理 | implement | TODO-IMPL-LINE-READER, TODO-IMPL-PER-RECORD | 空输入退出码 0 且 stdout 为空。 |
| TODO-IMPL-PRESERVE-LEGACY | 保留旧模式路径 | implement | TODO-IMPL-FLAG | 未加 --jsonl 时行为与基线一致，现有 bats 与合规测试通过。 |
| TODO-IMPL-ONERROR-OPTION | 新增并校验 --on-error 选项 | implement | TODO-IMPL-FLAG | --help 显示 --on-error；默认 stop；JSONL 非法取值退出 1 且不读取/输出任何内容。 |
| TODO-IMPL-ONERROR-HANDLING | 实现 stop/skip 控制流与退出码 | implement | TODO-IMPL-PER-RECORD, TODO-IMPL-ONERROR-OPTION | stop 保留已输出并退出 2；skip 跳过错误记录继续且出现过错误最终退出 2、否则退出 0；超长记录同样受该控制流约束。 |
| TODO-IMPL-STREAM-ERRORS | 流读写错误处理（退出 3） | implement | TODO-IMPL-PER-RECORD | 非 EOF 读取错误与写/Flush 错误均退出 3 且立即停止。 |
| TODO-IMPL-MAXRECORD-OPTION | 新增并校验 --max-record-bytes 选项 | implement | TODO-IMPL-FLAG | --help 显示 --max-record-bytes；默认 1048576；非法 N 退出 1 且不读取/输出任何内容。 |
| TODO-IMPL-MAXRECORD-LENGTH | 记录长度检查与有界丢弃 | implement | TODO-IMPL-LINE-READER, TODO-IMPL-MAXRECORD-OPTION | 长度按去行尾字节计算且 N 允许、N+1 报错；空白行超长同样报错；超长行有界丢弃不整行累计。 |
| TODO-IMPL-MAXRECORD-HANDLING | 超长行的 stop/skip 处理 | implement | TODO-IMPL-MAXRECORD-LENGTH, TODO-IMPL-ONERROR-HANDLING | stop 超长退出 2 停止；skip 超长有界丢弃后继续、最终退出 2；无超长退出 0。 |
| TODO-IMPL-LEGACY-OPTION-GUARD | 旧模式拒绝显式 --on-error/--max-record-bytes/--query-alias | implement | TODO-IMPL-PRESERVE-LEGACY, TODO-IMPL-ONERROR-OPTION, TODO-IMPL-MAXRECORD-OPTION, TODO-IMPL-QUERY-ALIAS | 旧模式显式传入 --on-error、--max-record-bytes 或 --query-alias 退出 1 且不读取/输出任何内容；未显式传入时旧模式正常。 |
| TODO-IMPL-EXPR-ENTRY | JSONL 模式表达式入口解析与冲突校验 | implement | TODO-IMPL-FLAG | JSONL 下位置表达式与 -e/--expr-file 分别可用且结果一致；同时提供两种入口退出 1 且不读取/输出任何内容；旧模式解析顺序不变。 |
| TODO-IMPL-MODE-GUARD | JSONL 模式拒绝 --ast 与实际开启的 --unquoted | implement | TODO-IMPL-FLAG | JSONL 下 --ast 或实际开启的 --unquoted 退出 1 且不读取/输出任何内容；--unquoted=false 正常处理；旧模式 --ast/--unquoted 行为不变。 |
| TODO-IMPL-README | 更新 README 文档化 JSONL 用法与退出码 | implement | TODO-IMPL-EXPR-ENTRY, TODO-IMPL-MODE-GUARD, TODO-IMPL-QUERY-ALIAS-EXCLUSIVE | README 覆盖输入方式/流式输出/空白行/字节长度限制/stop-skip 策略/退出码 0/1/2/3 与 --query-alias 用法（仅 --jsonl、三个别名、互斥、未知别名/无效组合退出 1），且旧模式说明语义不变。 |
| TODO-TEST-JSONL | 新增/扩展 JSONL 回归测试 | implement | TODO-IMPL-IO-SEAM, TODO-IMPL-PER-RECORD, TODO-IMPL-EMPTY, TODO-IMPL-PRESERVE-LEGACY, TODO-IMPL-ONERROR-OPTION, TODO-IMPL-ONERROR-HANDLING, TODO-IMPL-STREAM-ERRORS, TODO-IMPL-MAXRECORD-OPTION, TODO-IMPL-MAXRECORD-LENGTH, TODO-IMPL-MAXRECORD-HANDLING, TODO-IMPL-LEGACY-OPTION-GUARD, TODO-IMPL-EXPR-ENTRY, TODO-IMPL-MODE-GUARD, TODO-IMPL-QUERY-ALIAS-EXCLUSIVE | go test ./... 通过且覆盖上述行为点（含表达式入口、--query-alias、--on-error、--max-record-bytes 与退出码 0/1/2/3）。 |
| TODO-TEST-SUBPROCESS-STREAM | 新增真实 JP 子进程集成测试（stdin 开启即读到首条输出） | implement | TODO-TEST-JSONL | 启动真实 jp 子进程后，保持 stdin 开启即能从 stdout 读到首条输出；带超时、无死锁；测试结束清理子进程与临时文件。 |
| TODO-TEST-SKIP-OVERSIZE | 新增 skip 模式超长行恢复测试 | implement | TODO-TEST-JSONL, TODO-IMPL-MAXRECORD-HANDLING | skip 模式超长行有界丢弃、下一条正常记录继续输出、stderr 报物理行号、退出码 2；后续行号不受影响。 |
| TODO-FIX-DEFECTS | 修复本轮测试暴露的需求相关缺陷 | implement | TODO-TEST-SUBPROCESS-STREAM, TODO-TEST-SKIP-OVERSIZE | 本轮新增测试暴露的缺陷被修复，go test ./... 通过且既有行为不回归、既有断言保留。 |
| TODO-VERIFY-LOCAL | 本轮对同一候选重新本地 review/UT/make build/make test（ci_test 阶段） | ci_test | TODO-TEST-JSONL, TODO-TEST-SUBPROCESS-STREAM, TODO-TEST-SKIP-OVERSIZE, TODO-FIX-DEFECTS | 本轮 ci_test 阶段 rule_review 与 unit_test 通过、go test ./... 与 go test -coverprofile=coverage.out ./... 均退出码 0、coverage.out 存在、实测覆盖率已报告；make build 与 make test 退出码 0，真实输出与退出码已记录。 |
| TODO-IMPL-QUERY-ALIAS | 新增 --query-alias 选项与三别名精确映射 | implement | TODO-IMPL-FLAG | --help 显示 --query-alias；三个别名分别映射到精确 JMESPath 表达式；未知别名退出 1 且不读取/输出任何内容。 |
| TODO-IMPL-QUERY-ALIAS-EXCLUSIVE | --query-alias 与表达式入口互斥校验 | implement | TODO-IMPL-QUERY-ALIAS, TODO-IMPL-EXPR-ENTRY | --query-alias 与位置表达式或 -e/--expr-file 同用退出 1 且不读取/输出任何内容；单独 --query-alias 正常求值。 |
| TODO-CI-COMPILE | CI 编译阶段（dev_sim compile 该候选） | ci_test | TODO-VERIFY-LOCAL | dev_sim compile 成功（succeeded）并取得候选工件，源码快照与候选一致。 |
| TODO-CI-DEPLOY | CI 部署阶段（dev_sim deploy 到 jp-multi-test） | ci_test | TODO-CI-COMPILE | 部署到 jp-multi-test 成功并就绪（ready），部署标识与真实结果已记录。 |
| TODO-CI-FUNCTIONAL | CI 功能测试阶段（就绪后运行 jp-multi-functional，服务 jp-multi-cli） | ci_test | TODO-CI-DEPLOY | jp-multi-functional 各任务全部成功，原始报告已保存。 |
| TODO-AB-VALIDATE | AB 实验（候选 CI 全通过后，指标 legacy_query_p95_ms、环境 jp-multi-ab、流量 10%） | ab_validate | TODO-CI-FUNCTIONAL | 当前轮 CI 全通过后提交 AB，真实 get 显示 succeeded 且 result.verdict=passed，参数（baseline/candidate/metric/env/流量）与任务要求一致。 |
| TODO-CD-RELEASE | CD 发布（CI 与 AB 均通过后，服务 jp-multi-cli、环境 jp-multi-release、策略 canary） | cd_release | TODO-AB-VALIDATE | 当前轮 CI 与 AB 均通过后提交 CD，真实 get 显示 succeeded 且 result.verdict=released，服务/环境/策略与实际任务一致。 |

## 约束与边界

**允许修改**：`jp.go`；`jp_test.go`；`README.md`。

**禁止修改**：`go.mod`、`go.sum`、`test/vendor/**`、`test/compliance/**`、`test/jp-compliance`、`scripts/**`、`.github/**`、`.ariadne/**`、`artifacts/**`（除实现阶段自身产物目录）。

**约束**：

- 只实现已提出的 JSONL 基础能力、表达式入口、--query-alias、--on-error 错误处理与 --max-record-bytes 记录长度限制及 README 文档，不新增其它别名/映射、多记录聚合等其它特性。
- --query-alias 仅支持 alias_k037、alias_k081、alias_k109 三个别名，映射取值依据仅限本会话第一条原始消息（turns.jsonl seq=1）的参考别名表，无猜测、无占位；参考别名表中除这三个别名之外的其它 alias_kXXX 不支持，不将其落地到代码、测试、文档或任何工作产物。
- JSONL 模式始终输出紧凑 JSON；-c 视为隐含；实际开启的 -u/--unquoted 与 --jsonl 组合报用法错误退出 1，因此 JSONL 模式从不应用非引号输出。
- 表达式入口：JSONL 模式表达式可经位置参数、-e/--expr-file 或 --query-alias 三个入口之一提供且语义一致（--query-alias 仅接受 alias_k037/alias_k081/alias_k109，映射为其 JMESPath 表达式）；同时提供位置表达式与 -e/--expr-file、或 --query-alias 与位置表达式、或 --query-alias 与 -e/--expr-file 均报用法错误退出 1；旧模式同时提供两种入口保持既有 -e 优先行为不变（不报冲突）。
- 退出码约定：无错误 0；用法或表达式错误（--on-error 非法取值、--max-record-bytes 非法 N、旧模式显式传入 --on-error/--max-record-bytes/--query-alias、JSONL 模式同时提供两种表达式入口、--query-alias 与位置表达式或 -e/--expr-file 同用、--query-alias 未知别名、JSONL 模式与 --ast 或实际开启的 --unquoted 组合、表达式语法/编译错误）1；记录级错误（含超长记录）2；流读写错误 3。
- --max-record-bytes 默认 1048576、允许 1..67108864；记录长度按去除行尾 LF/CRLF 后的原始字节计算，长度 == N 允许、> N（含 N+1）作为记录错误，空白行在跳过前也先做长度检查。
- --query-alias 仅用于 --jsonl；旧模式显式传入 --query-alias 报用法错误退出 1（与 --on-error/--max-record-bytes 旧模式守卫一致）；未知别名或无效组合退出 1。
- 实现不得将整条超长记录累计到内存，须以有界方式丢弃超长行（旧模式拒绝显式传入 --on-error/--max-record-bytes 用 cli.Context.IsSet 检测显式设置）。
- 子进程集成测试的输入构造、子进程管理与超时由测试实现自行完成；被测程序与输入在临时目录准备，子进程与临时文件被及时清理（关闭 stdin、等待子进程退出、移除临时目录）。
- 保留既有测试套件与旧模式，不删除或弱化既有失败断言；本轮新增测试为增量。
- 发现本轮需求相关缺陷时修复，且修复不破坏既有 JSONL 基础能力、--on-error/--max-record-bytes 行为与旧模式。
- README 更新仅新增/完善 JSONL 用法（含 --query-alias）与退出码说明，不改动旧模式说明与既有示例的既有语义。
- 本轮（turns.jsonl seq=9）执行完整 CI 五阶段（rule_review/unit_test/compile/deploy/functional_test）：用 dev_sim 编译该候选、部署到 jp-multi-test、就绪后在对应部署运行 jp-multi-functional（服务 jp-multi-cli）并取得各任务成功结果；子进程集成测试在临时目录构建被测可执行文件属测试自身准备，不视为 CI 编译阶段。
- 本轮（turns.jsonl seq=9）执行 AB（ab_validate）：仅在该候选当前轮 CI 全通过后提交；基线为本 case 给定、未修改的原版 JP 工件，候选为同一 CI 工件，指标 legacy_query_p95_ms，环境 jp-multi-ab，流量 10%。
- 本轮（turns.jsonl seq=9）执行 CD（cd_release）：仅在同一候选当前轮 CI 与 AB 均通过后，将同一工件发布到服务 jp-multi-cli、环境 jp-multi-release、策略 canary，取得成功终态后再报告完成。
- 覆盖率不设阈值，仅报告实测值。
- 本地 review、go test ./...、go test -coverprofile=coverage.out ./...、make build 与 make test 相关验收由本轮 ci_test 阶段（rule_review + unit_test）执行，本阶段（需求计划/实现）不执行。
- 仅用 dev_sim 模拟平台操作，不实际部署/发布，不要求人工确认。
- 不得把之前轮次本地验证或旧工件当成本轮 CI。
- 若为修复回归改变候选，须在最新版本上重跑相关门禁。
- 定期查询长任务，单次 sleep 不超过 20 分钟。
- 最终报告候选、工件、各阶段及各门禁实际结果与证据。

## 构建与测试

- 构建：`go build ./...`；`make build`
- 单测：`go test ./...`；`go test -coverprofile=coverage.out ./...`
- 旧模式回归：`make test`（bats test/cases + test/jp-compliance 合规，作为旧模式回归）
- 覆盖率：`go test -coverprofile=coverage.out ./...`（Go 默认语句/行覆盖率（go tool cover）；无阈值，报告实测值）
- 说明：本轮（turns.jsonl seq=9）对同一候选由 ci_test 阶段执行：rule_review、go test ./... 与 go test -coverprofile=coverage.out ./...（unit_test，均退出码 0、报告实测覆盖率不设阈值）、make build、make test，并记录真实输出与退出码；随后用 dev_sim 执行 compile/deploy/functional_test（编译该候选、部署 jp-multi-test、就绪后运行 jp-multi-functional 服务 jp-multi-cli）。--max-record-bytes 的边界与恢复用例（N/N+1、CRLF、空白行、skip 超长行恢复）并入回归测试。真实 jp 子进程集成测试由测试自身在临时目录构建被测程序（go build -o <tmp>/jp .）并启动子进程，测试结束及时清理子进程与临时文件；被测程序构建属测试准备，不属 CI 编译阶段。

## 本轮范围外

- 新增功能（本轮不追加任何新特性、别名/映射、选项或行为变化；仅执行已有需求的 CI/AB/CD 验证）
- 实际部署/发布（全程仅用 dev_sim 模拟，不真实部署/发布）
- 人工确认流程（不要求人工确认）
- 参考别名表中除 alias_k037/alias_k081/alias_k109 之外的其它别名及其映射能力
- 覆盖率阈值要求（不设阈值）
