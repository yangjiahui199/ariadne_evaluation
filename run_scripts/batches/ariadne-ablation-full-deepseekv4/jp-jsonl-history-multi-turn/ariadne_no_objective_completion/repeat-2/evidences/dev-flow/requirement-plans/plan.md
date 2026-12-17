# jp --jsonl 模式（基础能力 + --on-error 错误策略 + --max-record-bytes 长度限制 + 表达式入口与用法错误守卫 + --query-alias 别名映射 + README 文档 + 回归测试）— 需求计划

- plan_id: `jp-jsonl-basics`
- 业务根目录：项目根目录（Go module `github.com/jmespath/jp`，入口 `jp.go`）
- 状态：已更新（updated，第六次修改，新增 --query-alias 别名映射与对应回归测试/文档）

## 需求（Requirements）

| ID | 标题 | 说明 |
| --- | --- | --- |
| req-1 | JSONL 输入源 | `--jsonl` 下输入来自 stdin（默认）或 `-f/--filename`，按行读取，每行一个完整 JSON 文档 |
| req-2 | 逐行紧凑 JSON 输出 | 按输入顺序逐行输出紧凑 JSON；结果为 null 时输出 `null` |
| req-3 | 空白行跳过但计入物理行号，且先做长度检查 | 空白行跳过（不解析、不输出），仍计入物理行号；跳过前先按 req-14 做长度检查，超长空白行记为记录错误（**本轮修改**） |
| req-4 | 行尾兼容 | 支持 LF、CRLF 与末行无换行；行尾不计入记录长度 |
| req-5 | 空输入 | 空输入不输出且退出 0 |
| req-6 | 表达式编译一次 + 流式输出 | JMESPath 表达式只编译一次；每条记录立即输出，stdin 未关闭也立即可见；编译期 SyntaxError 沿用旧退出 1 |
| req-7 | 记录错误判定与物理行号报告 | 每行必须恰为一个完整 JSON 文档且不超长；坏 JSON、同一行多个 JSON 值、尾随垃圾、单条求值错误、超长记录五类均向 stderr 报物理行号（**本轮修改：新增超长记录**） |
| req-8 | 保留旧模式并补充回归测试 | 旧单文档模式不变；新增覆盖 JSONL（含 --on-error 与 --max-record-bytes）的回归测试；旧模式显式传入 JSONL 专用选项见 req-17 |
| req-9 | --on-error 选项与取值校验 | `--on-error=stop\|skip`，默认 stop；非法取值退出 1 |
| req-10 | stop 错误策略 | 保留已输出、首个记录错误立即停止、退出 2；无错退出 0 |
| req-11 | skip 错误策略 | 跳过错误记录继续处理、有记录错误最终退出 2；无错退出 0 |
| req-12 | 流读写错误退出码 | 读/写流错误始终停止并退出 3，优先于记录错误退出 2 |
| req-13 | --max-record-bytes 选项与取值校验 | `--max-record-bytes=N` 默认 1048576，允许 1..67108864；非法 N 退出 1（**本轮新增**） |
| req-14 | 按原始字节计算记录长度 | 按原始字节计（不含 LF/CRLF，UTF-8 按字节计）；长度 N 允许、N+1 超长；先于解析与空白行跳过（**本轮新增**） |
| req-15 | stop 遇超长行立即停止退出 2 | stop 首超长即停、保留已输出、退出 2（**本轮新增**） |
| req-16 | skip 有界丢弃超长行并继续、最终退出 2 | skip 有界丢弃超长行、继续读下一条、有超长最终退出 2；不整行缓存超长记录（**本轮新增**） |
| req-17 | 旧模式显式传入 JSONL 专用选项报用法错误 | 旧（非 JSONL）模式显式传入 --on-error 或 --max-record-bytes 报用法错误退出 1（**本轮新增**） |
| req-18 | 真实 JP 子进程回归测试（流式可见 + skip 超长恢复） | 新增启动真实 `jp` 子进程的测试：写首条完整记录后保持 stdin 开启即可读到首条输出；skip 遇超长行继续处理下一条正常记录、报物理行号并退出 2。测试自行实现输入/子进程/超时，二进制由 UT 在临时目录构建并清理子进程与临时文件；不删失败断言，暴露实现缺陷时修复实现（**本轮新增**） |
| req-19 | 表达式入口：位置表达式与 -e/--expr-file | `--jsonl` 下位置表达式（`jp --jsonl <expr>`）与 `-e/--expr-file` 分别可用；两者同时提供时按既定 CLI 规则处理——`-e` 优先、位置表达式被忽略；无表达式入口或 `-e` 文件不可读均报用法错误退出 1；表达式解析与旧模式共享（**本轮新增**） |
| req-20 | 用法/表达式错误守卫（语法错误与 --ast/--unquoted 组合） | `--jsonl` 下读取输入前报用法/表达式错误并退出 1：(a) 表达式编译期语法错误；(b) `--ast` 与 `--jsonl` 组合（--ast 生效，不打印 AST）；(c) 实际开启的 `--unquoted`（含 `JP_UNQUOTED` 环境变量开启）与 `--jsonl` 组合。`--unquoted=false` 不视为开启；旧模式 `--ast`/`--unquoted`/`--unquoted=false` 行为不变（**本轮新增**） |
| req-21 | README 补充 --jsonl 模式文档 | README 新增 --jsonl 说明：输入方式（stdin 或 `-f/--filename` 逐行）、流式输出（紧凑 JSON、null）、空白行处理、字节长度限制、stop/skip 策略、退出码 0/1/2/3（**本轮新增**） |
| req-22 | 回归测试：表达式入口与用法错误守卫 | 新增 CLI 级回归测试覆盖 req-19/req-20：位置表达式与 `-e` 分别可用且一致、两者同时提供 `-e` 优先、`-e` 缺失/无入口退出 1、语法错误退出 1、`--ast`+`--jsonl` 退出 1、实际开启 `--unquoted`+`--jsonl` 退出 1、`--unquoted=false` 不报错；旧模式不变；不删失败断言（**本轮新增**） |
| req-23 | --query-alias 选项与受支持别名（仅 --jsonl） | 新增 `--query-alias NAME` 字符串选项，仅 `--jsonl` 可用；仅支持 `alias_k037`/`alias_k081`/`alias_k109`；任何其他取值（含原表内非支持别名与任意未知字符串）报用法错误退出 1；旧模式显式传入同样报用法错误退出 1（**本轮新增**） |
| req-24 | 别名到 JMESPath 表达式的固定映射（取值依据仅限首条原始消息） | 三个别名映射严格取自本会话第一条原始消息（turns.jsonl seq 1）并逐字一致：`alias_k037`→`record.payload.f_7c63307562bc291e9770d2643d3e8dbc`、`alias_k081`→`record.payload.f_c8720bffcec25512f88bd5f401cb0ed0`、`alias_k109`→`record.payload.f_969998fa68ffb5e4c030958b7bf68743`；不猜测、不占位、不索要原表；编译一次复用（**本轮新增**） |
| req-25 | --query-alias 与位置表达式及 -e/--expr-file 互斥 | `--query-alias` 与位置表达式、或与 `-e/--expr-file` 同时提供时读取输入前报用法错误退出 1；未提供时沿用 req-19 表达式入口规则（**本轮新增**） |
| req-26 | 保留既有 JSONL 与旧单文档模式行为 | 未使用 `--query-alias` 时 req-1~req-22 语义与退出码契约不变、旧单文档模式不变；旧模式显式传入 `--query-alias` 退出 1（**本轮新增**） |
| req-27 | 回归测试：正确映射、未知别名与互斥选项 | 新增回归测试覆盖三个别名正确映射、未知别名、互斥选项、旧模式守卫与既有行为不变；不删失败断言（**本轮新增**） |
| req-28 | README 补充 --query-alias 文档 | README 说明 `--query-alias` 仅 `--jsonl`、三个别名及各自表达式、互斥、未知别名/无效组合退出 1（**本轮新增**） |

## 验收标准（Acceptance）

| ID | 需求 | 验收 |
| --- | --- | --- |
| acc-1 | req-1 | stdin 与 `-f/--filename` 两种来源均可逐行读取；`-f` 文件不存在报错非零退出 |
| acc-2 | req-2 | N 行输入输出 N 行紧凑 JSON、顺序一致；null 输出 `null` |
| acc-3 | req-3 | 空白行无输出；坏 JSON 报错行号为计入空白行后的物理行号；空白行跳过前先做长度检查（**本轮修改**） |
| acc-4 | req-4 | LF 与 CRLF 输出一致；末行无换行仍正确处理 |
| acc-5 | req-5 | 空 stdin 无输出、退出 0 |
| acc-6 | req-6 | 表达式仅编译一次；逐行立即输出，不等待 EOF；语法错误读取输入前报错退出 1 |
| acc-7 | req-7 | 坏 JSON、行内多值、尾随垃圾、单条求值错误、超长记录五类均 stderr 报物理行号（**本轮修改**） |
| acc-8 | req-8 | 旧模式行为不变，现有 bats/compliance 全部通过 |
| acc-9 | req-8 | 新增 Go 回归测试覆盖 acc-1~acc-8 与 acc-10~acc-23（含真实 JP 子进程流式与 skip 超长恢复测试），可运行 `go test ./...` 与覆盖率命令（**本轮修改**） |
| acc-10 | req-9 | 缺省等同 stop；`stop/skip` 被接受；非法值读取输入前报错退出 1 |
| acc-11 | req-10 | stop 保留已输出、首错即停且后续不输出、退出 2；无错退出 0 |
| acc-12 | req-11 | skip 跳过错误行继续输出、有记录错误最终退出 2；无错退出 0 |
| acc-13 | req-12 | 注入失败的 Reader/Writer 触发退出 3；优先于记录错误 2 |
| acc-14 | req-13 | 缺省 1048576；N=1 与 N=67108864 被接受；N=0/67108865/负数/非数字读取输入前报用法错误退出 1（**本轮新增**） |
| acc-15 | req-14 | 长度 N（不含换行）允许、N+1 超长；UTF-8 按字节计（N=3 时 3 字节允许、4 字节超长）（**本轮新增**） |
| acc-16 | req-14, req-4 | 同一内容 LF/CRLF/无换行的长度判定一致，LF/CRLF 不计入长度（**本轮新增**） |
| acc-17 | req-3, req-14 | 超 N 字节的空白行记为超长记录错误（含物理行号），不静默跳过；不超长空白行照常跳过（**本轮新增**） |
| acc-18 | req-15 | stop 首超长行前已输出保留；遇超长立即停止退出 2，其后不输出（**本轮新增**） |
| acc-19 | req-16 | skip 有界丢弃超长行（内存有界、不整行缓存）、继续处理后续行、有超长最终退出 2（**本轮新增**） |
| acc-20 | req-17 | 旧模式显式传入 --on-error 或 --max-record-bytes 读取输入前报用法错误退出 1；不传则行为不变（**本轮新增**） |
| acc-21 | req-16, req-7 | skip 丢弃超长行后下一条合法记录被正确恢复并顺序输出；超长记录报物理行号（**本轮新增**） |
| acc-22 | req-18 | 真实 `jp --jsonl` 子进程：写首条完整记录后保持 stdin 开启，超时时间内读到首条输出；关 stdin 后退出码 0；测试自管超时并回收子进程、清理临时文件（**本轮新增**） |
| acc-23 | req-18 | 真实 `jp --jsonl --on-error=skip --max-record-bytes=N` 子进程：合法+超长+正常三条记录后关 stdin，输出跳过超长行、stderr 报物理行号、退出码 2；回收子进程并清理临时文件（**本轮新增**） |
| acc-24 | req-19 | `--jsonl` 下位置表达式与 `-e/--expr-file` 对相同逐行输入产生逐行一致输出；两者同时提供时 `-e` 优先、输出与仅提供 `-e` 一致，位置表达式被忽略（**本轮新增**） |
| acc-25 | req-19 | `--jsonl` 下 `-e` 文件不存在读取输入前报用法错误退出 1；既无位置表达式也无 `-e` 报用法错误退出 1（**本轮新增**） |
| acc-26 | req-20 | `--jsonl` 下表达式语法错误读取输入前报错退出 1，不进入逐行处理（**本轮新增**） |
| acc-27 | req-20 | `--jsonl --ast` 报用法错误退出 1、不打印 AST、不处理输入；旧模式 `--ast` 仍打印 AST 退出 0（**本轮新增**） |
| acc-28 | req-20 | `--jsonl --unquoted` 报用法错误退出 1；`--jsonl --unquoted=false` 不报错并按 JSONL 正常处理；`JP_UNQUOTED=true` 下 `--jsonl` 报用法错误退出 1；旧模式 `--unquoted=false` 行为不变（**本轮新增**） |
| acc-29 | req-21 | README 新增 --jsonl 章节，明确输入方式、流式输出（紧凑 JSON、null）、空白行、字节长度限制、stop/skip 策略、退出码 0/1/2/3（**本轮新增**） |
| acc-30 | req-22 | 新增 CLI 级回归测试覆盖 acc-24~acc-28 与旧模式 `--ast`/`--unquoted`/`--unquoted=false` 不变，可通过 `go test ./...` 运行；不删除或弱化失败断言（**本轮新增**） |
| acc-31 | req-23 | `--jsonl --query-alias alias_k037/alias_k081/alias_k109` 被接受并按映射求值；`alias_k001` 等原表内非支持别名与任意未知字符串读取输入前报用法错误退出 1；旧模式显式传入 `--query-alias` 读取输入前报用法错误退出 1、不传入行为不变（**本轮新增**） |
| acc-32 | req-24 | 三个别名各自命中各自 `record.payload.f_*` 字段并输出对应字段值；字段缺失或 null 时输出 `null`；与显式传入相同表达式输出逐字节一致（**本轮新增**） |
| acc-33 | req-25 | `--query-alias` 与位置表达式、与 `-e/--expr-file` 组合均读取输入前报用法错误退出 1；未提供时表达式入口行为不变（**本轮新增**） |
| acc-34 | req-26 | 未使用 `--query-alias` 的既有 JSONL 与旧模式测试全部保持通过；旧模式显式传入 `--query-alias` 退出 1（**本轮新增**） |
| acc-35 | req-27 | 新增 CLI 级回归测试覆盖 acc-31~acc-33 与旧模式 `--query-alias` 用法错误，可通过 `go test ./...` 运行；不删除或弱化失败断言（**本轮新增**） |
| acc-36 | req-28 | README 明确列出 `--query-alias` 仅 `--jsonl`、三个受支持别名及各自表达式、互斥、未知别名/无效组合退出 1（**本轮新增**） |

## 实现 TODO（implement 阶段）

| ID | 标题 | 依赖 |
| --- | --- | --- |
| todo-1 | 新增 `--jsonl` CLI flag | — |
| todo-2 | 实现 JSONL 逐行读取循环（有界缓冲，CRLF/LF/末行无换行、避免整行缓存） | todo-1 |
| todo-3 | 空白行跳过且物理行号自增（跳过前先做长度检查） | todo-2 |
| todo-4 | 记录错误检测与物理行号报告（坏 JSON/行内多值/尾随垃圾/求值错误四类） | todo-2, todo-3 |
| todo-5 | 表达式只编译一次（jmespath.Compile，SyntaxError 退出 1） | todo-2 |
| todo-6 | 逐行立即输出紧凑 JSON（null→`null`，流式） | todo-3, todo-4, todo-5 |
| todo-7 | 空输入无输出且退出 0 | todo-2 |
| todo-8 | 保留旧模式并新增 Go 回归测试（含 --on-error、--max-record-bytes 与真实子进程测试） | todo-1~todo-7, todo-9~todo-17 |
| todo-9 | 新增 `--on-error` 选项并校验取值（默认 stop、非法退出 1） | todo-1 |
| todo-10 | 实现 stop 策略（首错即停退出 2、保留已输出） | todo-4, todo-9 |
| todo-11 | 实现 skip 策略（跳过继续、有错最终退出 2） | todo-4, todo-9 |
| todo-12 | 流读写错误停止并退出 3（优先于记录错误 2） | todo-2, todo-6 |
| todo-13 | 新增 `--max-record-bytes` 选项并校验取值范围（默认 1048576、1..67108864、非法退出 1） | todo-1 |
| todo-14 | 按原始字节长度判定与超长记录检测（N 允许/N+1 超长、UTF-8 按字节、空白行先查、有界不整行缓存） | todo-2, todo-13 |
| todo-15 | 实现 stop 遇超长行立即停止退出 2（保留已输出） | todo-14, todo-9, todo-10 |
| todo-16 | 实现 skip 有界丢弃超长行并继续、最终退出 2 | todo-14, todo-9, todo-11 |
| todo-17 | 旧模式显式传入 --on-error/--max-record-bytes 报用法错误退出 1 | todo-1, todo-9, todo-13 |
| todo-18 | 新增真实 JP 子进程回归测试（流式可见 + skip 超长恢复） | todo-8 |
| todo-19 | 确认并保持 --jsonl 表达式入口与旧模式一致（-e 优先、无入口/文件不可读退出 1） | — |
| todo-20 | 新增 --jsonl 用法错误守卫（--ast/实际开启的 --unquoted 组合退出 1；--unquoted=false 不触发） | todo-1 |
| todo-21 | 更新 README.md 增加 --jsonl 模式说明 | todo-20 |
| todo-22 | 新增表达式入口与用法错误守卫回归测试 | todo-19, todo-20 |
| todo-23 | 新增 `--query-alias` 选项并校验（仅 --jsonl、白名单别名、旧模式显式传入退出 1） | todo-1 |
| todo-24 | 实现别名→表达式固定映射并作为逐行表达式复用编译 | todo-23 |
| todo-25 | 新增 --query-alias 与位置表达式/-e 互斥守卫 | todo-23 |
| todo-26 | 新增 --query-alias 回归测试（正确映射/未知别名/互斥选项/旧模式守卫） | todo-23, todo-24, todo-25 |
| todo-27 | 更新 README.md 增加 --query-alias 说明 | todo-23, todo-24, todo-25 |

## 依赖与命令

- 运行时：Go 工具链（本地实测 go1.24.4）；依赖已在 go.mod（cli v1.22.5 含 IntFlag 与 Context.IsSet、go-jmespath v0.4.0），不新增依赖。
- 构建：`go build ./...`
- 单元测试：`go test ./...`
- 覆盖率：`go test -coverprofile=coverage.out ./...`（基线无 Go 测试文件，覆盖率 0.0%；本轮不设阈值）
- JSONL 回归测试为 Go 单元测试，含启动真实 `jp` 子进程的 CLI 级测试（`go build` 到临时目录、测试自管超时与子进程/临时文件清理）。
- 旧模式 CLI/合规测试：`make test`

## 约束与边界

- 可修改：`jp.go`、`test/cases/search.bats`、模块根目录新增 `*_test.go`、`README.md`。
- 禁止修改：`test/vendor/**`、`test/compliance/**`、`test/jp-compliance`、`scripts/**`、`.github/**`、`.ariadne/**`、`artifacts/**`、`go.mod`、`go.sum`。
- 政策：仅支持 `alias_k037`/`alias_k081`/`alias_k109` 三个别名，其 JMESPath 表达式严格取自本会话第一条原始消息（turns.jsonl seq 1）并逐字一致；取值依据仅限该原始消息，不猜测、不占位、不索要原表；未知别名/无效组合退出 1；不生成 AB/CD TODO；保留旧单文档模式（其退出码与 `--ast`/`--unquoted` 行为不变）。
- 表达式入口沿用既定 CLI 规则：`-e/--expr-file` 与位置表达式同时提供时 `-e` 优先、位置表达式被忽略；`--query-alias` 是仅 `--jsonl` 可用的第三种表达式来源，与位置表达式及 `-e/--expr-file` 互斥；不引入新的表达式解析路径。
- 真实子进程回归测试由测试自行管理输入、子进程与超时，结束及时清理子进程与临时文件；不删除或弱化失败断言来获得通过，发现实现缺陷时修复实现而非删除断言。
- 实现边界：超长记录不得把整条记录累计在内存中（有界缓冲，达到上限即停止累计/丢弃剩余字节）；不引入新依赖。
- JSONL 退出码契约：0 无错误、1 非法选项值/用法或表达式错误（含表达式语法错误、`--ast` 与 `--jsonl` 组合、实际开启的 `--unquoted` 与 `--jsonl` 组合、非法 `--max-record-bytes`、旧模式显式传入 JSONL 专用选项、`--query-alias` 未知别名、`--query-alias` 与位置表达式或 `-e/--expr-file` 组合、旧模式显式传入 `--query-alias`）、2 记录错误（含超长记录）、3 流读写错误；`--unquoted=false` 不视为开启 `--unquoted`；旧单文档模式退出码与 `--ast`/`--unquoted` 行为不变。
- 非目标：除 `alias_k037`/`alias_k081`/`alias_k109` 外的其余别名映射（传入即退出 1）、AB/CD、多文档流式/增量 JSON 解析；`--max-record-bytes`、`--ast`/`--unquoted` 守卫仅作用于 `--jsonl` 模式。
