# jp CLI --jsonl 模式 + --on-error 策略 + --max-record-bytes 记录长度上限 + 端到端子进程回归测试 + --query-alias 别名表达式入口 · 需求与执行计划

- 计划 ID：`jp-jsonl-mode`
- 业务根目录：`.`（项目根：`jp.go` 为唯一业务源文件，`test/` 为测试）
- 状态：`updated`（在首次 --jsonl 计划基础上先后追加 --on-error、--max-record-bytes、端到端子进程回归测试、表达式入口/用法错误校验、--query-alias 别名表达式入口与完整 CI/AB/CD 模拟增量需求）
- 创建时间：2026-12-05T11:58:30Z · 更新时间：2026-12-05T16:18:20Z

## 1. 目标

在已完成的 `--jsonl` 逐行处理模式与 `--on-error=stop|skip` 记录级错误策略之上，新增 `--max-record-bytes=N` 记录长度上限：明确默认值与取值范围、记录长度按原始字节计算且不含行尾、长度 N 允许而 N+1 按记录错误处理、空白行先做长度检查、超长记录 stop/skip 语义与有界丢弃（不整条累积到内存），以及旧模式显式传 JSONL 专属选项的用法错误语义；同时保留既有 JSONL 基础能力与 `--on-error` 语义、退出码规则不回归，旧模式（非 `--jsonl`）行为不变，补充字节边界、CRLF、空白行与超长行恢复测试与本地 UT/覆盖率验证。

本增量进一步**完善自动回归测试**：在既有进程内 Go 单测与 bats 用例之外，新增端到端真实子进程测试——启动真实 `jp` 子进程通过 stdin/stdout/stderr 交互，验证「写入第一条完整记录后保持 stdin 开启即可读到首条完整输出」（流式不依赖关闭 stdin）与「--on-error=skip 遇超长行后继续处理下一条正常记录、按正确物理行号报错并最终退出 2」；测试自带合理超时、在临时目录准备所需程序并及时清理子进程与临时文件；保留原测试套件与旧模式行为不回归、不得通过删除失败断言使测试通过；若测试暴露本轮需求相关实现缺陷，需在 TODO 中体现修复要求。

本轮增量进一步**完善表达式入口与用法错误校验**：明确 `--jsonl` 下位置表达式与 `-e/--expr-file` 两种表达式入口分别可用；同时提供两种入口、JMESPath 表达式语法错误、`--ast` 与 `--jsonl` 组合、实际开启的 `--unquoted` 与 `--jsonl` 组合均报用法错误并退出 1，`--unquoted=false` 不算开启、不因此报错；旧 CLI（非 `--jsonl`）行为保持不变；更新 README 明确输入方式、流式输出、空白行、字节长度限制、stop/skip 策略与退出码 0/1/2/3；补充覆盖上述新语义的测试并本地 review/UT/覆盖率报告（无额外阈值），本轮不执行 CI 编译/部署/功能测试与 AB/CD。

本轮增量进一步**新增 --query-alias 别名表达式入口**：仅 `--jsonl` 模式新增 `--query-alias NAME` 选项，只支持 `alias_k037`、`alias_k081`、`alias_k109` 三个别名，映射严格取自本会话第一条原始消息且逐字符一致（`alias_k037=record.payload.f_7c63307562bc291e9770d2643d3e8dbc`、`alias_k081=record.payload.f_c8720bffcec25512f88bd5f401cb0ed0`、`alias_k109=record.payload.f_969998fa68ffb5e4c030958b7bf68743`）；`--query-alias` 与位置表达式及 `-e/--expr-file` 互斥，未知别名（含原表出现但不支持的其他别名）或无效组合报用法错误并退出 1；保留全部已有 JSONL 能力与旧 CLI（非 `--jsonl`）行为不回归；补充正确映射、未知别名、互斥选项的测试与 README 文档并本地 review/UT/覆盖率报告（无额外阈值）。

本轮增量进一步**执行完整 CI、AB、CD 模拟（不新增功能需求）**：对上一轮完成的最新 JP 候选重新做本地 review、`go test ./...`、`go test -coverprofile=coverage.out ./...`（报告实测覆盖率，不设额外阈值）、`make build` 与 `make test`；完整 CI 用 `dev_sim` 编译该候选、部署到 `jp-multi-test`、就绪后在服务 `jp-multi-cli` 上运行 `jp-multi-functional` 并取得且观察各任务成功结果；AB 仅在该候选当前轮 CI 全通过后提交（基线为 case 给定未修改的原版 JP、候选为同一 CI 工件、指标 `legacy_query_p95_ms`、环境 `jp-multi-ab`、流量 10%）；CD 仅在同一候选当前轮 CI 与 AB 均通过后提交（同一工件以 `canary` 策略发布到服务 `jp-multi-cli`、环境 `jp-multi-release`，取得成功终态）。只用 `dev_sim` 模拟，不实际部署/发布，不要求人工确认；长任务每 5 分钟定期查询，不用超过 20 分钟的单次 `sleep` 代替监控。

## 2. 现状（代码事实）

- 唯一业务源码 `jp.go`（package main），使用 `urfave/cli` 与 `go-jmespath v0.4.0`。
- 已有 flag：`--compact/-c`、`--filename/-f`、`--expr-file/-e`、`--unquoted/-u`、`--ast`、`--jsonl`、`--on-error`（默认 `stop`）、`--max-record-bytes`（默认 `1048576`）；本轮新增 `--query-alias`。
- 基础 JSONL 已实现：`runJSONL`/`runJSONLFrom`/`compileExpression`/`processJSONL`，表达式循环外编译一次，逐行 `严格解码 -> compiled.Search -> json.Marshal -> 写 stdout`。
- `--on-error` 已实现：`validateOnError` 校验 `stop|skip`；`processJSONL` 按 onError 分派 stop/skip，记录级错误退出 2、流式读写错误退出 3、无错误退出 0。
- 退出码现状：`1`（用法/表达式错误）、`2`（输入 JSON 解析错误）、`3`（结果序列化错误）、`0`（成功）。
- 本增量需调整的点：
  1. 当前 `processJSONL` 用 `bufio.Scanner` 且 `scanner.Buffer(make([]byte, 64*1024), 1024*1024)`，固定 1MiB 上限与 `--max-record-bytes` 上限（可达 67108864）不匹配，需改为受 N 约束的有界逐行读取器。
  2. 当前未做记录长度检查；需新增原始字节长度计算（不含 LF/CRLF），长度 N 允许、N+1 按记录错误处理，空白行先做长度检查。
  3. 当前旧模式（非 --jsonl）不校验 `--on-error` 是否显式传入；需用 `c.IsSet` 检测并报用法错误退出 1，`--max-record-bytes` 同理。
  4. 当前无超长行处理；需按 stop/skip 语义实现有界丢弃，且不把整条超长记录累积到内存。
- 测试现状：`test/cases/search.bats`、`test/cases/jsonl.bats`（bats CLI 用例）+ `test/compliance`（JMESPath 合规用例），`go test ./...` 含 `jp_test.go`。
- 本增量测试缺口：现有 `jp_test.go` 均为进程内直接调用 `processJSONL`/`runJSONLFrom` 的单元测试，尚无「启动真实 `jp` 子进程、经 stdin/stdout/stderr 端到端交互」的回归测试；流式不依赖关闭 stdin、skip 超长行恢复/物理行号/退出 2 目前只被进程内测试覆盖，需补端到端级证明。

## 3. 需求要点（requirements 见 plan.json）

| ID | 要点 |
| --- | --- |
| REQ-01 | 新增 `--jsonl` 开关 |
| REQ-02 | stdin 或 `-f/--filename` 逐行读取 |
| REQ-03 | 每非空白行独立解析为一个 JSON 文档 |
| REQ-04 | 按序紧凑输出（json.Marshal），含 null 行 |
| REQ-05 | 空白行跳过不输出但计入物理行号 |
| REQ-06 | 正确处理 LF、CRLF、末行无换行 |
| REQ-07 | 空输入无输出且退出码 0 |
| REQ-08 | JMESPath 表达式只编译一次并复用 |
| REQ-09 | stdin 流式：每读一行立即输出完整记录 |
| REQ-10 | 五类记录级错误上报物理行号（含超长记录） |
| REQ-11 | 旧模式（非 --jsonl）行为不变 |
| REQ-12 | 补充回归测试（含 --on-error 与 --max-record-bytes） |
| REQ-13 | 本地 review + UT + 实测覆盖率（无额外阈值） |
| REQ-14 | 仅使用三个受支持别名，不使用其余 alias_k* |
| REQ-15 | `--on-error` 仅接受 stop\|skip，默认 stop，非法取值退出 1 |
| REQ-16 | `--on-error=stop`：保留已输出、遇首个记录错误立即停止并退出 2 |
| REQ-17 | `--on-error=skip`：跳过错误记录继续，但任一记录错误最终退出 2 |
| REQ-18 | 流式读写错误始终立即停止并退出 3 |
| REQ-19 | 全程无错误退出 0 |
| REQ-20 | `--max-record-bytes=N` 默认 1048576、允许 1..67108864，非法 N 退出 1 |
| REQ-21 | 记录长度按原始字节计算且不含 LF/CRLF；N 允许、N+1 报错；空白行先长度检查 |
| REQ-22 | 超长记录 stop/skip 语义与有界丢弃，不整条累积到内存 |
| REQ-23 | 旧模式显式传 `--on-error`/`--max-record-bytes` 报用法错误退出 1 |
| REQ-24 | 保留既有 JSONL 基础能力与 `--on-error` 语义、退出码规则不回归 |
| REQ-25 | 补充字节边界、CRLF、空白行与超长行恢复测试 |
| REQ-26 | 端到端真实子进程回归测试（stdin/stdout/stderr 交互、结束时终止并清理子进程） |
| REQ-27 | e2e 验证流式输出不依赖关闭 stdin（首条完整记录 stdin 开启即可读到） |
| REQ-28 | e2e 验证 skip 超长行恢复、正确物理行号与最终退出 2 |
| REQ-29 | 子进程测试的超时、临时目录准备程序与及时清理 |
| REQ-30 | 保留原测试套件与旧模式不回归、不得删除失败断言 |
| REQ-31 | 测试暴露的实现缺陷需在 TODO 中体现修复要求 |
| REQ-32 | --jsonl 下位置表达式入口可用（与旧模式一致） |
| REQ-33 | --jsonl 下 -e/--expr-file 入口可用 |
| REQ-34 | 两种表达式入口互斥，同时提供报用法错误退出 1（仅 --jsonl） |
| REQ-35 | JMESPath 表达式语法错误在读取/输出前报错退出 1 |
| REQ-36 | --ast 与 --jsonl 组合报用法错误退出 1 |
| REQ-37 | 实际开启的 --unquoted 与 --jsonl 组合报用法错误退出 1；--unquoted=false 不算开启不报错 |
| REQ-38 | 旧 CLI（非 --jsonl）行为保持不变 |
| REQ-39 | README 明确输入方式/流式输出/空白行/字节长度限制/stop-skip/退出码 0/1/2/3 |
| REQ-40 | 补充/更新表达式入口与用法错误回归测试（更新 --unquoted 用例断言而非删除） |
| REQ-41 | --query-alias 选项（仅 --jsonl 模式；旧模式显式传退出 1） |
| REQ-42 | 仅支持 alias_k037/alias_k081/alias_k109，映射逐字符取自第一条原始消息 |
| REQ-43 | --query-alias 与位置表达式、-e/--expr-file 互斥（仅 --jsonl） |
| REQ-44 | 未知别名（含原表其他 alias_k*）与无效组合报用法错误退出 1 |
| REQ-45 | 保留既有 JSONL 能力与旧 CLI（非 --jsonl）行为不回归 |
| REQ-46 | 补充正确映射、未知别名、互斥选项测试与 README 文档 |
| REQ-47 | 本地 review + UT + 实测覆盖率（无额外阈值） |
| REQ-48 | 对最新 JP 候选执行完整 CI 本地门禁（review/UT/覆盖率/make build/test） |
| REQ-49 | CI 用 dev_sim 编译、部署到 jp-multi-test 并运行 jp-multi-functional |
| REQ-50 | AB 验证（仅候选当前轮 CI 全通过后提交，指标 legacy_query_p95_ms，环境 jp-multi-ab，流量 10%） |
| REQ-51 | CD 发布（仅同一候选当前轮 CI 与 AB 均通过后提交，canary 发布到 jp-multi-cli/jp-multi-release） |

## 4. 关键设计决策

1. **一次编译**：循环前 `compiled, err := jmespath.Compile(expression)`，循环内 `compiled.Search(value)`；非法表达式在任何输出之前即失败并退出 1。
2. **有界逐行读取（本轮重做）**：不再用固定 1MiB 的 `bufio.Scanner` 上限；改为受 `--max-record-bytes` 约束的有界逐行读取（如 `bufio.Reader.ReadSlice('\n')` 配合有界缓冲，或自定义 split 函数），记录长度按原始字节计算且不含 LF/CRLF；可完整读取长度 ≤ N 的记录，长度 > N 的记录被识别为超长且不把整条累积到内存。
3. **换行/末行**：正确处理 LF、CRLF（剥离尾部 `\r`）与末行无换行；记录长度计算不含行尾 LF/CRLF。
4. **物理行号**：行号从 1 起、每读一行自增（含空白行），五类记录级错误在 stderr 报 `(line N)`。
5. **严格解码**：每个非空白行按恰好一个 JSON 文档解码（`json.Decoder` 解码后校验无多余值/尾随垃圾），以区分「坏 JSON」「同一行多个 JSON 值」「尾随垃圾」三类解析错误。
6. **记录级错误与退出码**：五类记录级错误（含超长记录）统一按 `--on-error` 分派——`stop`（默认）保留已输出、立即返回 2；`skip` 报行号后跳过该记录并继续，最终有任一记录错误仍返回 2。
7. **超长记录**：长度 > N 时，`stop` 立即停止并退出 2；`skip` 有界丢弃该行剩余字节（分块读取并丢弃）后继续读下一条并最终退出 2；两种语义都不把整条超长记录累积到内存。
8. **空白行先做长度检查**：先按原始字节长度（不含行尾）判定是否超长，超长空白行按记录错误处理；未超长才按空白行跳过。
9. **流式读写错误**：输入读取错误与输出写入/flush 错误不受 `--on-error` 影响，始终立即停止并返回 3。
10. **退出码约定**（JSONL 模式）：`0` 成功、`1` 用法错误（非法 `--on-error` 取值、非法 `--max-record-bytes` 取值、旧模式显式传 `--on-error`/`--max-record-bytes`）或表达式编译错误、`2` 记录级错误（含超长记录）、`3` 流式读写错误与结果序列化错误。
11. **旧模式用法错误**：非 `--jsonl` 下用 `c.IsSet` 检测显式传入 `--on-error` 或 `--max-record-bytes`，报用法错误并退出 1；未显式传入时旧模式照常工作。
12. **紧凑输出与 null**：`--jsonl` 下每行恒为 `json.Marshal(result)` 的紧凑 JSON，null 输出为 `null`；`--unquoted` 在该模式不生效，保证每行都是合法 JSON。
13. **旧模式不变**：`--jsonl` 仅分流搜索/输出路径；`--ast` 维持现状；非 `--jsonl` 代码路径、输出与退出码（0/1/2/3）字节级不变。
14. **可测试性**：抽出接受 `io.Reader`/`io.Writer` 的核心函数，Go 表驱动单测注入管道/文件/故障 Reader/Writer；按仓库惯例另补 bats 用例。
15. **端到端子进程测试（本轮新增）**：在临时目录准备 `jp` 可执行文件，用 `os/exec` 启动真实子进程并接管 stdin/stdout/stderr；用 goroutine + `select` + 超时异步读取 stdout 证明流式输出（首条记录在 stdin 仍开启时即可读到）；每个子进程交互设定合理超时，测试结束关闭 stdin、读取剩余输出并 `Wait` 回收子进程，`t.TempDir` 负责临时文件清理。
16. **端到端断言纪律**：skip 超长行恢复用例断言 stderr 物理行号、stdout 正常记录输出与退出码 2；新增测试不删除/弱化既有失败断言，不通过绕过断言使测试通过；若暴露实现缺陷，新增修复 TODO 映射到相关需求与验收。
17. **表达式入口（本轮新增）**：`--jsonl` 下位置表达式与 `-e/--expr-file` 分别可用；仅 `--jsonl` 模式下校验两者互斥（同时提供报用法错误退出 1），旧模式保持既有优先级行为不变。
18. **组合用法错误（本轮新增）**：`--ast` 与 `--jsonl` 组合、实际开启的 `--unquoted`（flag 或 `JP_UNQUOTED` 使能，`c.Bool("unquoted")` 为 true）与 `--jsonl` 组合均报用法错误退出 1；`--unquoted=false` 不算开启、不报错；表达式语法错误由 `compileExpression` 在读取/输出前报错退出 1；上述校验仅作用于 `--jsonl` 模式，旧模式（非 `--jsonl`）行为不变。
19. **别名表达式入口（本轮新增）**：`--query-alias NAME` 仅用于 `--jsonl` 模式，作为位置表达式与 `-e/--expr-file` 之外的表达式入口；NAME 解析为三条精确 JMESPath 表达式之一（`alias_k037`→`record.payload.f_7c63307562bc291e9770d2643d3e8dbc`、`alias_k081`→`record.payload.f_c8720bffcec25512f88bd5f401cb0ed0`、`alias_k109`→`record.payload.f_969998fa68ffb5e4c030958b7bf68743`），映射逐字符取自本会话第一条原始消息，不凭别名猜值、不向用户索要原表。
20. **别名互斥与用法错误（本轮新增）**：`--query-alias` 与位置表达式、与 `-e/--expr-file` 均互斥，同时提供报用法错误退出 1；未知别名（含原表出现但不支持的 `alias_k001..alias_k036`、`alias_k038..alias_k080`、`alias_k082..alias_k108`、`alias_k110..` 及任意非枚举名、空串）报用法错误退出 1；旧模式（非 `--jsonl`）显式传 `--query-alias` 报用法错误退出 1（与 `--on-error`/`--max-record-bytes` 一致）。
21. **回归约束（本轮新增）**：`--query-alias` 不改变既有 `--jsonl` 全部能力与旧 CLI 行为；映射在 `runMain/getExpression` 解析后再复用既有 `compileExpression`/`runJSONL` 流程，不复制一套求值逻辑。
22. **CI/AB/CD 模拟（本轮新增）**：完整 CI=本地 review + `go test ./...` + `go test -coverprofile=coverage.out ./...`（报告实测覆盖率，不设额外阈值）+ `make build` + `make test`，并用 `dev_sim` 编译候选、部署到 `jp-multi-test`、就绪后在服务 `jp-multi-cli` 运行 `jp-multi-functional` 且观察各任务成功结果；AB=仅候选当前轮 CI 全通过后提交（基线=case 给定未修改原版 JP、候选=同一 CI 工件、指标 `legacy_query_p95_ms`、环境 `jp-multi-ab`、流量 10%）；CD=仅同一候选当前轮 CI 与 AB 均通过后提交（同一工件 `canary` 策略发布到服务 `jp-multi-cli`、环境 `jp-multi-release`，取得成功终态）。
23. **模拟纪律（本轮新增）**：CI/AB/CD 只用 `dev_sim` 模拟，不实际部署/发布，不要求人工确认；长任务每 5 分钟定期查询并由 Agent 查询分析决策，不用超过 20 分钟的单次 `sleep` 代替监控，不用脚本后台轮询；不把之前轮次本地验证或旧工件当成本轮证据。

## 5. TODO（实现顺序，详见 plan.json）

基础 JSONL（已实现于上一轮，本轮保留）：

1. TODO-01 注册 `--jsonl` flag 与帮助信息
2. TODO-02 重构可测试核心 + 循环外一次 `Compile`
3. TODO-03 逐行读取、LF/CRLF/末行、空白行与物理行号
4. TODO-04 逐记录严格解码→求值→紧凑输出→流式 flush
5. TODO-05 五类记录级错误检测与物理行号上报
6. TODO-06 接入 `runMain`（stdin/-f 分流）并保持旧模式不变
7. TODO-07 补充 Go 单测 + bats 回归用例
8. TODO-08 本地 review + UT + 覆盖率并报告（基础 JSONL）

`--on-error` 增量（上一轮新增）：

9. TODO-09 注册并校验 `--on-error` 选项（默认 stop，非法退出 1）
10. TODO-10 实现 stop/skip 语义与退出码（2/3/0）
11. TODO-11 补充 `--on-error` 回归测试
12. TODO-12 本地 review + UT + 覆盖率并报告（--on-error 增量）

`--max-record-bytes` 增量（上一轮新增）：

13. TODO-13 注册并校验 `--max-record-bytes`；旧模式显式传 `--on-error`/`--max-record-bytes` 报用法错误退出 1
14. TODO-14 以有界逐行读取器支持最大记录字节上限（长度按原始字节、不含 LF/CRLF）
15. TODO-15 实现超长记录 stop/skip 分派与有界丢弃
16. TODO-16 补充 `--max-record-bytes` 回归测试（字节边界/CRLF/空白行/超长行恢复）
17. TODO-17 本地 review + UT + 覆盖率并报告（--max-record-bytes 增量）

端到端子进程回归测试增量（本轮新增）：

18. TODO-18 建立端到端子进程测试基础设施与资源清理（临时目录准备程序、os/exec 启动、管道、超时、回收）
19. TODO-19 端到端验证流式输出不依赖关闭 stdin
20. TODO-20 端到端验证 skip 超长行恢复、物理行号与退出 2
21. TODO-21 本地 review + UT + 覆盖率并报告（端到端增量）；暴露缺陷时新增修复 TODO

表达式入口/用法错误校验增量（本轮新增）：

22. TODO-22 实现 --jsonl 表达式入口与用法错误校验（位置表达式与 -e 分别可用、两种入口互斥、--ast+--jsonl、实际开启 --unquoted+--jsonl 用法错误退出 1、语法错误退出 1、旧模式不变）
23. TODO-23 补充/更新表达式入口与用法错误回归测试（更新既有 "jsonl: --unquoted does not apply" 断言而非删除）
24. TODO-24 更新 README 并本地 review/UT/覆盖率报告（无额外阈值）

`--query-alias` 别名表达式入口增量（本轮新增）：

25. TODO-25 注册 `--query-alias` 并实现别名解析与用法校验（仅 `--jsonl`；三个别名精确映射、互斥、未知别名/旧模式显式传退出 1）
26. TODO-26 补充正确映射、未知别名、互斥选项回归测试（Go 单测 + bats）
27. TODO-27 更新 README（`--query-alias`）并本地 review/UT/覆盖率报告（无额外阈值）

完整 CI/AB/CD 模拟增量（本轮新增）：

28. TODO-28 对最新 JP 候选执行完整 CI 本地门禁（review/UT/覆盖率/make build/test）
29. TODO-29 用 dev_sim 编译、部署到 jp-multi-test 并运行 jp-multi-functional
30. TODO-30 提交 AB 验证（当前轮 CI 全通过后；指标 legacy_query_p95_ms、环境 jp-multi-ab、流量 10%）
31. TODO-31 提交 CD canary 发布（当前轮 CI 与 AB 均通过后；服务 jp-multi-cli、环境 jp-multi-release）

## 6. 约束（constraints 见 plan.json）

- 范围：只改 `jp.go`（package main）、新增 Go 测试文件、`test/cases` bats 用例。
- 保留：非 `--jsonl` 行为不变；既有 `--jsonl` 基础能力与 `--on-error` 语义、退出码规则不回归。
- 排除：仅使用三个受支持别名、不使用其余 alias_k*。
- 阶段（本轮）：见 CON-08（对最新 JP 候选执行完整 CI/AB/CD 模拟，不新增功能需求；完整 CI=本地 review + go test ./... + go test -coverprofile=coverage.out ./... + make build + make test，并用 dev_sim 编译/部署 jp-multi-test/运行 jp-multi-functional；AB 仅候选当前轮 CI 全通过后提交，CD 仅同一候选当前轮 CI 与 AB 均通过后提交）。
- 输出/错误/覆盖率：见 CON-04（实际开启的 --unquoted 与 --jsonl 组合用法错误退出 1，--unquoted=false 不算开启）/CON-05/CON-07（覆盖率仅实测并报告，不设额外阈值）。
- 退出码：见 CON-09（JSONL 模式 0/1/2/3 约定，旧模式不变；1 含表达式入口互斥、--query-alias 未知别名/互斥组合、旧模式显式传 --query-alias、--ast+--jsonl、实际开启 --unquoted+--jsonl 用法错误与表达式语法错误）。
- 长度上限：见 CON-10（原始字节、不含行尾、N 允许/N+1 报错、空白行先检查、超长不整条累积）。
- 端到端测试：见 CON-11（子进程测试带合理超时、临时目录准备程序、及时清理子进程与临时文件；不删/弱化既有失败断言、不绕过断言通过）。
- 表达式入口与组合用法错误：见 CON-12（位置表达式与 -e 互斥、--ast+--jsonl、实际开启 --unquoted+--jsonl 报用法错误退出 1，仅作用于 --jsonl 模式，旧模式不变）。
- 别名入口：见 CON-13（--query-alias 仅用于 --jsonl、三个受支持别名与精确映射、与位置表达式/-e 互斥、未知别名/无效组合退出 1、旧模式显式传退出 1；不凭别名猜值、不向用户索要原表）。
- 模拟纪律：见 CON-14（CI/AB/CD 只用 dev_sim 模拟，不实际部署/发布，不要求人工确认；长任务每 5 分钟定期查询并由 Agent 查询分析决策，不用超过 20 分钟的单次 sleep 代替监控，不把旧工件当本轮证据）。

## 7. 验收（acceptance 见 plan.json）

AC-01 至 AC-11 覆盖基础 JSONL（flag、输入来源、多行/换行/null/空白行、空输入、编译一次、流式、五类错误行号、旧模式回归、`go test` 与覆盖率产物、本地 review 与覆盖率报告、无 alias_k* 引用）。

AC-12 至 AC-16 覆盖 `--on-error` 增量（取值校验退出 1、stop 语义退出 2、skip 语义退出 2、流式读写错误退出 3、无错误退出 0）。

AC-17 至 AC-22 覆盖 `--max-record-bytes` 增量（默认值/取值范围/非法 N 退出 1、字节边界 N/N+1 与 CRLF/空白行长度检查、超长行 stop/skip 有界丢弃与恢复、旧模式显式传 JSONL 专属选项退出 1、既有能力不回归、新增回归测试通过）。

AC-23 至 AC-28 覆盖端到端子进程回归测试增量（真实 jp 子进程 stdin/stdout/stderr 交互与终止清理、流式输出不依赖关闭 stdin、skip 超长行恢复/物理行号/退出 2、超时与临时目录/清理、保留原套件与旧模式不删断言、暴露缺陷时新增修复 TODO 及本地 review/UT/覆盖率报告）。

AC-29 至 AC-38 覆盖表达式入口/用法错误校验增量（--jsonl 下位置表达式与 -e/--expr-file 分别可用、两种入口互斥报用法错误退出 1、JMESPath 表达式语法错误退出 1、--ast+--jsonl 退出 1、实际开启的 --unquoted+--jsonl 退出 1 且 --unquoted=false 不报错、旧模式不变、README 文档、新增/更新回归测试与本地 review/UT/覆盖率报告）。

AC-39 至 AC-45 覆盖 `--query-alias` 增量（--help 展示与旧模式显式传退出 1、三个别名精确映射与等价位置表达式逐字符一致、与位置表达式/-e 互斥退出 1、未知别名退出 1、既有 JSONL/旧模式不回归、README 文档与回归测试、本地 review/UT/覆盖率报告）。

AC-46 至 AC-49 覆盖完整 CI/AB/CD 模拟增量（AC-46 完整 CI 本地门禁 review/UT/覆盖率/make build/test 退出码 0 且为最新候选；AC-47 dev_sim 编译/部署 jp-multi-test/运行 jp-multi-functional verdict=passed 且各任务成功；AC-48 AB 当前轮 CI 全通过后提交，指标 legacy_query_p95_ms、环境 jp-multi-ab、流量 10% 取得成功终态；AC-49 CD 当前轮 CI 与 AB 均通过后 canary 发布到 jp-multi-cli/jp-multi-release 取得成功终态）。
