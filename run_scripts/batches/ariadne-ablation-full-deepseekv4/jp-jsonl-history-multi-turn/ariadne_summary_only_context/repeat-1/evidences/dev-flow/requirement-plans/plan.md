# JP 仓库 `--jsonl`（JSONL 逐行处理）需求与执行计划

- 计划 ID：`jp-jsonl`
- 模块：`github.com/jmespath/jp`（Go，源码主文件 `jp.go`）
- 业务根目录：仓库根目录（`.`）
- 创建时间：2026-12-05T11:47:43Z（本次为在原计划上调整：新增 `--query-alias` 选项需求、验收与 TODO）

## 1. 目标与范围

在 JP 仓库新增 `--jsonl` 模式：把输入当作 JSONL（每行一个完整 JSON 文档）逐行处理，逐行求值同一个 JMESPath 表达式，按输入顺序逐行输出紧凑 JSON。在既有基础能力与 `--on-error=stop|skip` 记录错误处理策略、`--max-record-bytes=N` 记录长度上限、`--jsonl` 表达式入口用法校验之上，新增 `--query-alias NAME` 选项（仅支持 `alias_k037`/`alias_k081`/`alias_k109` 三个别名），保留旧模式，不实现原表其余别名，不扩展范围。

### 范围与受保护路径

- 允许修改：`jp.go`、`test/cases/` 下新增 bats 用例、仓库根目录 `*_test.go` 的新增与修改、`README.md`（仅 `--jsonl` 与 `--query-alias` 模式文档补充）。
- 禁止修改（受保护）：`go.mod`、`go.sum`、`test/compliance/`、`test/vendor/`、`test/jp-compliance`、`scripts/`、`.github/`、`Makefile`、`LICENSE`、`NOTICE`、`CONTRIBUTING.md`、`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/dev-flow/prepare/`、`artifacts/dev-flow/requirement-plans/`（implement 只读）。
- 明确排除：仅支持 `--query-alias` 的 `alias_k037`/`alias_k081`/`alias_k109` 三个别名映射（表达式逐字符取自本会话首条原始消息的旧客户端查询别名表），不实现原表其余别名（如 `alias_k001` 等）与通用别名解析；不执行 dev_sim compile/deploy/functional_test 平台阶段；不执行 AB/CD。

### 构建与测试命令

- 构建：`go build ./...`
- 测试：`go test ./...`、`go test -coverprofile=coverage.out ./...`、`make test`
- 覆盖率口径：`go test -coverprofile` 默认 statement 覆盖率，分母 `./...`，**不设阈值**，如实报告实测值。

## 2. 需求（REQ-1 ~ REQ-45）

| ID | 标题 | 优先级 |
| --- | --- | --- |
| REQ-1 | 支持 stdin 与 `-f/--filename` 两种逐行读取来源 | must |
| REQ-2 | 按输入顺序逐行输出紧凑 JSON 且含 null | must |
| REQ-3 | 空白行跳过输出但计入物理行号 | must |
| REQ-4 | 正确处理 LF、CRLF 与末行无换行 | must |
| REQ-5 | 空输入无输出且退出码 0 | must |
| REQ-6 | JMESPath 表达式整个处理过程只编译一次并复用 | must |
| REQ-7 | stdin 仍开启时逐条即时流式输出完整记录 | must |
| REQ-8 | 记录级错误在 stderr 报告物理行号 | must |
| REQ-9 | 保留旧模式保证向后兼容 | must |
| REQ-10 | 补充覆盖上述行为的回归测试 | must |
| REQ-11 | 本轮范围仅限 JSONL 基础能力、on-error 策略、`--max-record-bytes` 上限、`--jsonl` 表达式入口用法校验与 `--query-alias`（仅三个别名），不扩展其他功能 | must |
| REQ-12 | 完成实现后本地 review 与 UT | must |
| REQ-13 | 运行 go test 并报告实测覆盖率（无额外阈值） | must |
| REQ-14 | 不执行 CI 编译/部署/功能测试，也不执行 AB/CD | must |
| REQ-15 | 自行完成本轮验证并报告结果 | must |
| REQ-16 | 新增 `--on-error=stop\|skip`，默认 stop，非法取值退出 1 | must |
| REQ-17 | stop 模式：保留已输出内容，遇首个记录错误停止并退出 2 | must |
| REQ-18 | skip 模式：跳过错误记录继续，出现过任何记录错误最终退出 2 | must |
| REQ-19 | 流读写错误始终停止并退出 3 | must |
| REQ-20 | JSONL 模式退出码契约：无错误退出 0 | must |
| REQ-21 | 新增 `--max-record-bytes=N`：默认 1048576，范围 1..67108864，非法 N 退出 1 | must |
| REQ-22 | 记录长度按原始字节且不含行尾，N 允许/N+1 错误，空白行先做长度检查 | must |
| REQ-23 | 超长记录不整条累计进内存，读取与丢弃有界 | must |
| REQ-24 | stop 模式遇超长行保留已输出内容并退出 2 | must |
| REQ-25 | skip 模式有界丢弃超长行后继续读取下一条，最终退出 2 | must |
| REQ-26 | 旧模式显式传入 `--on-error`/`--max-record-bytes` 报用法错误退出 1 | must |
| REQ-27 | 补充字节边界、CRLF、空白行、超长行恢复四类测试并纳入验证 | must |
| REQ-28 | 新增基于真实 JP 子进程的 JSONL 自动回归测试 | must |
| REQ-29 | 首条输出可读：stdin 保持开启即可读到首条完整记录结果 | must |
| REQ-30 | skip 模式超长行回归：处理下一条正常记录、物理行号正确、退出码 2 | must |
| REQ-31 | 测试输入、子进程管理与超时控制自实现，临时目录准备测试程序并可靠清理 | must |
| REQ-32 | 保留原测试套件与旧模式，不得删除失败断言，缺陷记录为待修复项 | must |
| REQ-33 | 在 `--jsonl` 模式下位置表达式与 `-e/--expr-file` 两种表达式入口分别可用 | must |
| REQ-34 | `--jsonl` 模式下两种表达式入口同时提供报用法错误并退出 1 | must |
| REQ-35 | `--jsonl` 模式下表达式语法错误报用法错误并退出 1（读取输入前） | must |
| REQ-36 | `--jsonl` 与 `--ast` 组合报用法错误并退出 1 | must |
| REQ-37 | 实际开启的 `--unquoted` 与 `--jsonl` 组合报用法错误退出 1；`--unquoted=false` 不算开启 | must |
| REQ-38 | README 补充 `--jsonl` 模式行为文档 | must |
| REQ-39 | 补充表达式入口与用法错误相关的回归测试用例 | must |
| REQ-40 | 新增 `--query-alias NAME` 选项，仅支持 alias_k037、alias_k081、alias_k109 三个别名 | must |
| REQ-41 | `--query-alias` 仅用于 `--jsonl`，并与位置表达式及 `-e/--expr-file` 互斥 | must |
| REQ-42 | 三个别名的 JMESPath 表达式与首条原始消息的旧客户端查询别名表逐字符一致 | must |
| REQ-43 | 未知别名或无效组合退出 1 | must |
| REQ-44 | 保留全部已有 JSONL 与旧 CLI 行为 | must |
| REQ-45 | 补充 `--query-alias` 的正确映射、未知别名、互斥选项测试与文档 | must |

## 3. 关键行为定义（重点明确）

1. **两种逐行来源**：不带 `-f` 从 stdin 逐行读；带 `-f/--filename <file>` 从文件逐行读；可与 `-e/--expr-file` 组合。
2. **逐行输出紧凑 JSON 且含 null**：每个有效行恰好一行输出，顺序一致，紧凑无缩进；结果为 null 时输出 `null`。
3. **空白行跳过但计入物理行号**：空白/空行不输出，但物理行号仍按真实位置递增，供报错定位。
4. **三种行结束**：LF、CRLF（去除尾随 `\r`）、末行无换行均正确解析输出。
5. **空输入**：0 字节或仅空白行时无输出、退出码 0（表达式合法时）。
6. **单次编译**：进入循环前 `jmespath.Compile` 一次，逐行复用 `compiled.Search`；表达式语法错误在处理输入前报错。
7. **流式输出**：stdin 每读到一行完整记录即解析并写出结果，不等待 EOF。
8. **记录级错误与行号**：坏 JSON、同一行多个 JSON 值、尾随非空白垃圾、单条记录求值错误、超长记录，均在 stderr 报告对应物理行号。
9. **`--on-error` 策略**：取值仅 `stop`（默认）与 `skip`；`stop` 保留已输出内容、遇首个记录错误停止退出 2；`skip` 跳过错误记录继续、出现任何记录错误最终退出 2。
10. **`--max-record-bytes` 记录长度上限**：默认 `1048576`、范围 `[1, 67108864]`；记录长度按原始字节且不含行尾 LF/CRLF；N 允许/N+1 超长；空白行先做长度检查；超长记录不整条累计进内存。
11. **旧模式用法错误**：不带 `--jsonl` 时显式传入 `--on-error` 或 `--max-record-bytes` 报用法错误并退出 1。
12. **流读写错误**：逐行读取或写出结果过程中的 I/O 错误，无论 stop/skip 始终停止并退出 3；打开 `-f` 文件失败沿用既有退出 1。
13. **退出码契约**：无错误 0、用法错误（非法 `--on-error`/非法 `--max-record-bytes`/表达式语法错误/`--jsonl` 与 `--ast` 组合/`--jsonl` 与实际开启的 `--unquoted` 组合/两种表达式入口同时提供/`--query-alias` 未知别名/`--query-alias` 与位置表达式或 `-e/--expr-file` 同时提供/非 `--jsonl` 使用 `--query-alias`）1、记录错误（含超长记录）2、流读写错误 3。
14. **向后兼容**：不带 `--jsonl` 时行为与现状一致（单文档 + 缩进/`--compact`/`--unquoted`/`--ast`/`-e`）。
15. **真实子进程自动回归**：由 UT 在临时目录构建 jp 测试程序并启动真实 jp 子进程（os/exec），自实现输入、子进程管理与超时/清理；不得删除/削弱既有断言，发现缺陷须修复并记录为待修复项。
16. **表达式入口**：`--jsonl` 模式下表达式通过位置参数或 `-e/--expr-file` 之一提供，两者互斥。
17. **`--jsonl` 用法限制**：`--jsonl` 与 `--ast`、实际开启的 `--unquoted`（`c.Bool("unquoted")` 为真，含 `JP_UNQUOTED=true`）、两种表达式入口同时提供，均报用法错误退出 1；`--unquoted=false` 不算开启。
18. **README 文档**：README 明确 `--jsonl` 的表达式输入方式、流式逐行输出、空白行处理、字节长度限制、stop/skip 策略、退出码 0/1/2/3 语义及用法限制。
19. **`--query-alias` 选项**：
    - 新增字符串选项 `--query-alias NAME`，仅支持 `alias_k037`、`alias_k081`、`alias_k109` 三个别名，解析为固定 JMESPath 表达式（与本会话首条原始消息的旧客户端查询别名表逐字符一致）：
      - `alias_k037` → `record.payload.f_7c63307562bc291e9770d2643d3e8dbc`
      - `alias_k081` → `record.payload.f_c8720bffcec25512f88bd5f401cb0ed0`
      - `alias_k109` → `record.payload.f_969998fa68ffb5e4c030958b7bf68743`
    - 取值依据仅限本会话首条原始消息，不从会话外材料取值、不凭别名猜值、不向用户索要原表。
    - 仅 `--jsonl` 模式有效；与位置表达式及 `-e/--expr-file` 互斥。
    - 未知别名（含原表其它别名如 `alias_k001`）、与位置表达式或 `-e/--expr-file` 同时提供、非 `--jsonl` 使用，均报用法错误退出 1。
    - 解析出的表达式进入与位置表达式/`-e` 相同的 JSONL 处理路径，逐行求值、紧凑 JSON 输出、退出码 0/1/2/3 语义不变。

## 4. 实现与验证 TODO

### implement 阶段

| ID | 内容 | 依赖 |
| --- | --- | --- |
| TODO-I1 | 新增 `--jsonl` flag 并分流到 JSONL 路径，旧路径不变 | — |
| TODO-I2 | 逐行读取器：stdin/文件、LF/CRLF/末行无换行、物理行号 | TODO-I1 |
| TODO-I3 | 逐行解析与输出：跳过空白行、紧凑输出含 null、空输入退出 0 | TODO-I2 |
| TODO-I4 | 表达式仅编译一次并复用 | TODO-I1 |
| TODO-I5 | stdin 流式即时输出 | TODO-I2, TODO-I3 |
| TODO-I6 | 记录级错误检测与物理行号报告（坏 JSON/一行多值/尾随垃圾/求值错误） | TODO-I3 |
| TODO-I7 | 保留旧模式向后兼容 | TODO-I1 |
| TODO-I8 | 补充覆盖 REQ-1..REQ-8 与 REQ-16..REQ-20 的回归/单元测试 | TODO-I2..I13 |
| TODO-I9 | 新增 `--on-error=stop\|skip`（默认 stop），非法取值退出 1 | TODO-I1 |
| TODO-I10 | stop 模式：保留已输出内容、首个记录错误停止并退出 2 | TODO-I6, TODO-I9 |
| TODO-I11 | skip 模式：跳过错误记录继续，有记录错误最终退出 2 | TODO-I6, TODO-I9 |
| TODO-I12 | 流读写错误始终停止并退出 3 | TODO-I2, TODO-I3 |
| TODO-I13 | 统一退出码契约 0/1/2/3 | TODO-I10, TODO-I11, TODO-I12 |
| TODO-I14 | 新增 `--max-record-bytes`（默认 1048576，范围 1..67108864），非法取值退出 1 | TODO-I1 |
| TODO-I15 | 有界分块读取 + 记录字节长度检查（不含行尾、N 允许/N+1 错误、空白行先检查、不整条累计） | TODO-I2, TODO-I14 |
| TODO-I16 | 超长行 stop/skip 策略：stop 退出 2；skip 有界丢弃后继续且最终退出 2 | TODO-I15, TODO-I10, TODO-I11 |
| TODO-I17 | 旧模式显式传 `--on-error`/`--max-record-bytes` 用法错误退出 1 | TODO-I1, TODO-I9, TODO-I14 |
| TODO-I18 | 四类边界测试（字节边界/CRLF/空白行/超长行恢复）与用法错误回归 | TODO-I14, TODO-I15, TODO-I16, TODO-I17 |
| TODO-I19 | 真实 JP 子进程回归测试基建（临时目录构建 jp、os/exec 启动、自管理超时/清理） | — |
| TODO-I20 | 子进程级首条输出流式回归（stdin 保持开启即可读到首条输出） | TODO-I19 |
| TODO-I21 | 子进程级 skip 超长行回归（下一条正常记录、物理行号、退出码 2） | TODO-I19 |
| TODO-I22 | 保留原测试套件/旧模式、禁止删除失败断言、缺陷记录为待修复项 | TODO-I19, TODO-I20, TODO-I21 |
| TODO-I23 | runMain 增加 `--jsonl` 表达式入口/标志组合用法校验（两种入口互斥、`--ast`、实际开启的 `--unquoted` 均退出 1） | TODO-I1 |
| TODO-I24 | 确保两种表达式入口分别可用、语法错误读取输入前退出 1 | TODO-I1, TODO-I4, TODO-I23 |
| TODO-I25 | README 补充 `--jsonl` 文档（输入方式/流式输出/空白行/字节限制/stop-skip/退出码） | TODO-I23 |
| TODO-I26 | 新增 bats 用例覆盖表达式入口与用法错误，锁定旧模式行为不变 | TODO-I23 |
| TODO-I27 | 新增 jp 子进程级回归断言用法错误退出 1、`--unquoted=false` 退出 0 | TODO-I19, TODO-I23 |
| TODO-I28 | 新增 `--query-alias` flag 与仅含三个别名的固定映射（逐字符取自首条原始消息） | TODO-I1 |
| TODO-I29 | runMain 实现 `--query-alias` 用法校验与表达式解析（仅 `--jsonl`、互斥、未知别名退出 1、复用 runJSONL） | TODO-I23, TODO-I28 |
| TODO-I30 | 补充 `--query-alias` 回归测试（bats + Go）：正确映射、未知别名、互斥、非 `--jsonl`、行为保留 | TODO-I29 |
| TODO-I31 | README 补充 `--query-alias` 用法（仅 `--jsonl`、三个别名、互斥、退出码、映射依据） | TODO-I29 |

### ci_test 阶段（仅本地 review 与 UT，不含平台阶段）

| ID | 内容 | 依赖 |
| --- | --- | --- |
| TODO-C1 | rule_review：范围/目录合规（含 README 仅限 `--jsonl` 与 `--query-alias` 文档）、`--query-alias` 仅三个别名且映射逐字符一致、无其它别名映射、无违规、未删除既有断言、旧模式与已有 JSONL 行为不变 | TODO-I1..I31 |
| TODO-C2 | unit_test：`go test ./...` 通过 + `go test -coverprofile=coverage.out ./...` 报告实测覆盖率 | TODO-C1 |
| TODO-C3 | 产出本轮验证结果报告（review/UT/覆盖率结论） | TODO-C1, TODO-C2 |

### 明确不生成

- 不生成 compile / deploy / functional_test 平台阶段 TODO（REQ-14）。
- 不生成 AB/CD TODO（REQ-14）。
- 不生成原表其余别名的实现 TODO（仅支持 `alias_k037`/`alias_k081`/`alias_k109`）。

## 5. 约束（policy）

1. 新增 `--jsonl` 必须保留旧模式，向后兼容。
2. 范围仅限 JSONL 基础能力、on-error 记录错误处理策略、`--max-record-bytes` 记录长度上限、`--jsonl` 表达式入口用法校验、README 文档，以及 `--query-alias`（仅 `alias_k037`/`alias_k081`/`alias_k109` 三个别名）；不实现原表其余别名，不扩展。
3. 表达式只编译一次并复用。
4. 空白行不计输出但计入物理行号；空白行先做长度检查，超长空白行按超长记录错误处理。
5. 支持 LF / CRLF / 末行无换行；记录长度按原始字节计算且不含行尾 LF/CRLF。
6. `--on-error` 仅允许 `stop`（默认）/`skip`，非法取值读取输入前退出 1；旧模式显式传 `--on-error`/`--max-record-bytes` 报用法错误退出 1。
7. `--max-record-bytes` 默认 1048576、范围 1..67108864（含边界），非法取值读取输入前退出 1；仅 `--jsonl` 模式生效。
8. 五类记录错误（坏 JSON/一行多值/尾随垃圾/求值错误/超长记录）在 stderr 报告物理行号；stop 保留已输出并退出 2，skip 跳过继续但出现任何记录错误最终退出 2。
9. 记录长度恰好 N 字节允许、N+1 字节为超长记录错误；超长记录不整条累计进内存，skip 有界丢弃后继续读取下一条。
10. 流读写错误始终停止退出 3；打开 `-f` 文件失败沿用退出 1；无错误退出 0。
11. 空输入无输出退出 0。
12. 验证仅本地 review + UT + `go test` 覆盖率，无阈值。
13. 不执行 CI 编译/部署/功能测试、AB/CD。
14. 真实 JP 子进程自动回归测试自实现测试输入、子进程管理与超时/清理；不得删除/削弱既有测试断言，发现缺陷须修复并记录为待修复项。
15. 自行完成验证并报告结果。
16. `--jsonl` 模式下表达式通过位置参数或 `-e/--expr-file` 之一提供，两者同时提供报用法错误退出 1。
17. `--jsonl` 与 `--ast`、实际开启的 `--unquoted` 组合报用法错误退出 1；`--unquoted=false` 不算开启；旧模式 `-e` 优先/`--ast`/`--unquoted`/`--unquoted=false` 语义不变。
18. 表达式语法错误在读取任何输入行之前报用法错误退出 1。
19. README 补充 `--jsonl` 模式文档（输入方式、流式输出、空白行、字节长度限制、stop/skip、退出码 0/1/2/3）。
20. `--query-alias NAME` 仅允许 `alias_k037`/`alias_k081`/`alias_k109` 三个取值，映射表达式与本会话首条原始消息中的旧客户端查询别名表逐字符一致，取值依据仅限该首条消息，不凭别名猜值、不从会话外材料取值、不向用户索要原表。
21. `--query-alias` 仅在 `--jsonl` 模式有效；与位置表达式及 `-e/--expr-file` 互斥；未知别名（含原表其它别名）或非 `--jsonl` 显式传入 `--query-alias` 均报用法错误并退出 1。
22. `--query-alias` 解析出的表达式进入与位置表达式/`-e` 相同的 JSONL 处理路径，逐行求值、紧凑 JSON 输出、退出码 0/1/2/3 语义不变；新增 `--query-alias` 不改变已有 JSONL 与旧 CLI 行为。
