# jp 需求与执行计划（requirement_plan）

- 项目根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/jp-jsonl-history-multi-turn/ariadne_no_objective_completion/repeat-1/workspace`
- 业务根目录：`.`（仓库 `github.com/jmespath/jp`，Go 项目）
- 计划动作：**updated**（在前几轮已通过门禁的 `--jsonl`、`--on-error=stop|skip`、`--max-record-bytes=N`、真实子进程级回归测试、表达式入口与组合限制需求上新增 `--query-alias` 需求）
- 更新时间：2026-12-05T15:00:00Z

## 摘要

在前几轮已通过门禁的需求（`--jsonl` 基础能力、`--on-error=stop|skip`、`--max-record-bytes=N` 及物理行号/退出码约定、真实子进程级自动回归测试、表达式入口与组合限制）之上，本轮为 `--jsonl` 新增 `--query-alias NAME` 选项：

- 仅支持 `alias_k037`、`alias_k081`、`alias_k109` 三个别名；
- 三个映射与本会话第一条原始消息（旧客户端查询别名表）完全一致，取值依据仅限该首条消息：
  - `alias_k037=record.payload.f_7c63307562bc291e9770d2643d3e8dbc`
  - `alias_k081=record.payload.f_c8720bffcec25512f88bd5f401cb0ed0`
  - `alias_k109=record.payload.f_969998fa68ffb5e4c030958b7bf68743`
- 该选项仅用于 `--jsonl`，与位置表达式及 `-e/--expr-file` 互斥；其他别名（即使原表存在）不支持，未知别名或无效组合退出 1。

保留全部已有 JSONL 与旧 CLI 行为，补充正确映射、未知别名与互斥选项的测试与文档。

保留第 2/3/4/5/6 轮已通过门禁的有效需求作为回归基线：`--jsonl` 基础能力、`--on-error=stop|skip`、`--max-record-bytes=N` 及物理行号/退出码约定、真实子进程级自动回归测试、表达式入口与组合限制。不生成 AB/CD TODO，CI 仅本地 rule_review 与 unit_test（`go test ./...` 与 `go test -coverprofile=coverage.out ./...`，报告实测覆盖率，不设额外阈值）。

## 有效需求

| ID | 标题 | 关键点 |
| --- | --- | --- |
| req-jsonl-mode | 新增 --jsonl 模式开关 | 新布尔 flag，开启后逐行处理 |
| req-jsonl-input | stdin 或 -f/--filename 逐行读取 | 复用现有输入来源二选一 |
| req-jsonl-line-output | 按输入顺序逐行紧凑 JSON（含 null） | json.Marshal 紧凑输出，null 不跳过 |
| req-jsonl-blank-lines | 空白行跳过但计入物理行号 | 错误行号按 1 起物理行号 |
| req-jsonl-line-endings | LF、CRLF、末行无换行 | CRLF 的 \r 不污染内容 |
| req-jsonl-empty-input | 空输入不输出且退出 0 | 无字节输入 → 无输出，退出 0 |
| req-jsonl-compile-once | JMESPath 只编译一次 | 循环外 Compile，循环内复用 |
| req-jsonl-streaming | stdin 仍开启时也立即输出完整记录 | 不缓冲到 EOF，逐行 flush |
| req-jsonl-bad-json | 记录级错误报物理行号 | 坏 JSON/同行多值/尾随垃圾/求值错误统一报行号 |
| req-legacy-mode | 保留旧单文档模式 | -c/-u/-e/--ast 与退出码不变 |
| req-regression-tests | 补充回归测试 | Go UT + bats CLI 用例 |
| req-local-verify | 本地 review 与 UT | go test ./... 与覆盖率，无阈值 |
| req-jsonl-on-error-flag | --on-error=stop\|skip（默认 stop） | 非法值退出 1 |
| req-jsonl-on-error-stop | stop：保留已输出、首个错误停止、退出 2 | 遇首个记录级错误即停 |
| req-jsonl-on-error-skip | skip：跳过错误继续、有错误最终退出 2 | 跳过错误记录继续处理 |
| req-jsonl-stream-errors | 流读写错误始终停止并退出 3 | 不受 --on-error 影响 |
| req-jsonl-no-error-exit | 无错误退出 0 | stop/skip 下无错误均退出 0 |
| req-jsonl-max-record-bytes-flag | --max-record-bytes=N（默认 1048576，1..67108864） | 非法值退出 1 |
| req-jsonl-max-record-bytes-measure | 长度按原始字节计且不含 LF/CRLF | N 允许、N+1 记录错误 |
| req-jsonl-max-record-bytes-blank | 空白行也先检查长度 | 超长空白行同样报物理行号 |
| req-jsonl-max-record-bytes-stop-skip | 超长行按 --on-error 处理、不累计整条 | stop 退出 2；skip 有界丢弃后继续、最终退出 2 |
| req-jsonl-max-record-bytes-legacy | 旧模式显式传 --on-error/--max-record-bytes 退出 1 | 用法错误、不影响不传的旧模式 |
| req-jsonl-subprocess-streaming-test | 真实子进程流式输出回归测试 | os/exec 启动 jp，首条完整记录后保持 stdin 开启，EOF 前读到首条输出 |
| req-jsonl-subprocess-skip-overlong-test | 真实子进程 skip 超长行恢复回归测试 | skip 有界丢弃超长行、继续下一条、stderr 报物理行号、退出 2 |
| req-jsonl-subprocess-test-harness | 测试自管子进程/输入/超时/临时目录与清理 | UT 在临时目录 go build jp，及时清理子进程与临时文件 |
| req-jsonl-expr-entry | 位置表达式与 -e/--expr-file 分别可用 | --jsonl 下二者各自独立提供表达式 |
| req-jsonl-expr-both-conflict | 同时提供两种入口报用法错误退出 1 | 位置参数 + -e 并存 → 读输入前退出 1 |
| req-jsonl-expr-syntax-error | 表达式语法错误报用法错误退出 1（读输入前） | jmespath 解析失败 → 退出 1，未读输入 |
| req-jsonl-ast-incompat | --ast 与 --jsonl 组合报用法错误退出 1 | --ast 仅保留旧单文档模式 |
| req-jsonl-unquoted-incompat | 实际开启的 --unquoted 与 --jsonl 组合退出 1 | --unquoted=false 不算开启 |
| req-readme-jsonl-doc | 更新 README 说明 --jsonl 用法与退出码约定 | 输入/流式/空白/字节/stop-skip/退出码 0·1·2·3 |
| req-jsonl-expr-entry-tests | 补充表达式入口与组合限制回归测试 | Go UT + bats 覆盖全部新场景 |
| req-query-alias-flag | 新增 --query-alias NAME 选项（仅 --jsonl） | 旧模式显式传入退出 1 |
| req-query-alias-map | 仅支持 alias_k037/alias_k081/alias_k109，映射与首条消息一致 | 取值依据仅限首条原始消息 |
| req-query-alias-conflict | --query-alias 与位置表达式/-e 互斥 | 并存退出 1（读输入前） |
| req-query-alias-unsupported | 其他别名不支持，未知别名退出 1 | 白名单外一律退出 1 |
| req-query-alias-tests | 补充正确映射/未知别名/互斥测试 | Go UT + bats 覆盖 |
| req-query-alias-doc | 补充 --query-alias 文档 | README --jsonl 小节说明 |

## 验收标准

- **ac-jsonl-basic**：两条 JSON 经 `./jp --jsonl foo` 输出两行紧凑结果，顺序一致（亦验证位置表达式入口）。
- **ac-jsonl-file**：`-f <file>` 与 stdin 结果等价。
- **ac-jsonl-null**：输入 `null` 输出一行 `null`。
- **ac-jsonl-blank**：空白行不输出；空白行之后的记录级错误报错行号为其物理行号。
- **ac-jsonl-endings**：LF / CRLF / 末行无换行均正确解析。
- **ac-jsonl-empty**：空输入无 stdout 输出且退出 0。
- **ac-jsonl-compile-once**：review 确认表达式只编译一次；非法表达式提前失败。
- **ac-jsonl-streaming**：stdin 未关闭（分块写入）时首行结果已输出。
- **ac-jsonl-bad-json**：坏 JSON、同一行多个 JSON 值、尾随垃圾均报物理行号。
- **ac-jsonl-eval-error**：单条求值错误报该记录物理行号。
- **ac-legacy**：`test/cases/search.bats` 既有用例全部通过（含 -f、-u、-e、--ast、坏表达式退出码）。
- **ac-regression**：新增回归测试使 `go test ./...` 真正运行用例；bats 全绿。
- **ac-local-verify**：`go test ./...` 退出 0；`go test -coverprofile=coverage.out ./...` 生成 coverage.out 并报告实测覆盖率（无阈值）。
- **ac-on-error-flag**：`--on-error=stop/skip` 均被接受；缺省等同 stop。
- **ac-on-error-invalid**：非法 `--on-error` 值退出 1 且 stderr 非空。
- **ac-on-error-stop**：`[正常, 错误, 正常]` 输入输出首条结果后停止，退出 2。
- **ac-on-error-skip**：`[正常, 错误, 正常]` 输入输出首尾两条结果、跳过错误，最终退出 2。
- **ac-stream-error**：读/写流错误立即停止并退出 3。
- **ac-no-error-exit**：无错误时退出 0。
- **ac-max-record-bytes-flag**：`--max-record-bytes=N` 被解析；缺省 1048576；help 含该选项。
- **ac-max-record-bytes-invalid**：`--max-record-bytes=0/-1/67108865/abc` 退出 1 且不读输入。
- **ac-max-record-bytes-boundary**：内容 N 字节允许、N+1 字节记录错误并报物理行号。
- **ac-max-record-bytes-crlf**：CRLF 的 `\r\n` 不计入长度。
- **ac-max-record-bytes-blank**：超长空白行先查长度并报物理行号。
- **ac-max-record-bytes-stop**：stop 遇超长行输出已输出记录后停止，退出 2。
- **ac-max-record-bytes-skip-recovery**：skip 有界丢弃超长行后继续、最终退出 2、内存有界。
- **ac-max-record-bytes-legacy**：旧模式显式传 `--on-error`/`--max-record-bytes` 退出 1。
- **ac-subprocess-streaming**：真实子进程下，首条完整记录后保持 stdin 开启，EOF 前读到首条输出。
- **ac-subprocess-skip-overlong**：skip 真实子进程下，超长行有界丢弃、下一条正常记录输出、stderr 报物理行号、退出 2。
- **ac-subprocess-harness**：测试自建临时目录与 jp 二进制、设置超时、结束（含失败）清理子进程与临时文件。
- **ac-subprocess-preserve-suite**：新增子进程测试不删除/放宽既有断言，旧模式与既有用例全保留且继续通过。
- **ac-jsonl-expr-file**：`-e/--expr-file` 在 `--jsonl` 下可独立提供表达式，结果与位置参数等价。
- **ac-jsonl-expr-both**：`--jsonl -e <file> foo` 同时两种入口 → 退出 1、stderr 非空、不读输入。
- **ac-jsonl-expr-syntax-error**：`--jsonl 'foo['` 语法错误 → 退出 1、stderr 非空、未读输入。
- **ac-jsonl-ast-incompat**：`--jsonl --ast foo` → 退出 1、stderr 非空、stdout 无 AST。
- **ac-jsonl-unquoted-incompat**：`--jsonl --unquoted foo`（或 `--unquoted=true`）退出 1；`--jsonl --unquoted=false foo` 退出 0 且输出紧凑 JSON。
- **ac-readme-jsonl-doc**：README 含 --jsonl 小节，逐项说明输入方式、流式输出、空白行、字节长度限制、stop/skip、退出码 0/1/2/3 及 --jsonl 与 --ast/--unquoted 不兼容。
- **ac-jsonl-expr-entry-regression**：Go UT + bats 覆盖表达式入口与组合限制全部场景且全绿；search.bats 旧用例无回归。
- **ac-query-alias-map**：三个别名输出分别与对应直接表达式逐字节一致、退出 0。
- **ac-query-alias-unknown**：`--query-alias=alias_k001`/`bogus` 退出 1、stderr 非空、未读输入。
- **ac-query-alias-conflict**：`--query-alias` + 位置参数 / `-e` / 三者并存均退出 1、未读输入。
- **ac-query-alias-legacy**：旧模式显式传 `--query-alias` 退出 1；search.bats 全绿。
- **ac-query-alias-doc**：README 的 --jsonl 小节含 --query-alias 说明且与实现一致。
- **ac-query-alias-regression**：Go UT + bats 覆盖正确映射/未知别名/互斥/旧模式且全绿，无回归。

## 实现 TODO（implement 阶段）

| ID | 标题 | 依赖 |
| --- | --- | --- |
| todo-imp-flag | 新增 --jsonl 布尔 flag | - |
| todo-imp-reader | 逐行 JSONL 读取器（物理行号/行尾，有界读取） | todo-imp-flag |
| todo-imp-compile-once | 表达式循环外只编译一次 | todo-imp-flag |
| todo-imp-process-loop | 解码→求值→紧凑输出（立即 flush） | todo-imp-reader, todo-imp-compile-once |
| todo-imp-error-handling | 记录级错误检测与物理行号上报 | todo-imp-process-loop |
| todo-imp-legacy-preserve | 保留旧单文档模式 | todo-imp-flag |
| todo-imp-tests | 补充回归测试（Go UT + bats） | todo-imp-process-loop, todo-imp-error-handling, todo-imp-legacy-preserve |
| todo-imp-on-error-flag | 新增 --on-error=stop\|skip（默认 stop，非法退出 1） | todo-imp-flag |
| todo-imp-on-error-stop-skip | stop/skip 控制流与退出码 2 | todo-imp-error-handling, todo-imp-on-error-flag |
| todo-imp-stream-errors | 流读写错误退出 3 | todo-imp-process-loop |
| todo-imp-tests-on-error | 补充 --on-error 回归测试 | todo-imp-on-error-stop-skip, todo-imp-stream-errors |
| todo-imp-max-record-bytes-flag | 新增 --max-record-bytes=N 并校验范围（非法退出 1） | todo-imp-flag |
| todo-imp-max-record-bytes-reader | 有界逐行读取与字节长度判定（不含 LF/CRLF） | todo-imp-reader, todo-imp-max-record-bytes-flag |
| todo-imp-max-record-bytes-handling | 超长行接入 --on-error（空白行先查长度、stop/skip） | todo-imp-max-record-bytes-reader, todo-imp-on-error-stop-skip |
| todo-imp-max-record-bytes-legacy | 旧模式显式传 JSONL 专属选项退出 1 | todo-imp-legacy-preserve, todo-imp-max-record-bytes-flag |
| todo-imp-tests-max-record-bytes | 补充 --max-record-bytes 回归测试（边界/CRLF/空白/恢复） | todo-imp-max-record-bytes-handling, todo-imp-max-record-bytes-legacy |
| todo-imp-tests-subprocess | 补充真实子进程回归测试（流式首条输出 + skip 超长行恢复） | todo-imp-process-loop, todo-imp-max-record-bytes-handling |
| todo-imp-expr-entry | 实现 --jsonl 表达式入口与不兼容组合用法校验 | todo-imp-flag, todo-imp-compile-once |
| todo-imp-readme-jsonl | 更新 README 说明 --jsonl 用法与退出码约定 | todo-imp-expr-entry |
| todo-imp-tests-expr-entry | 补充表达式入口与组合限制回归测试（Go UT + bats） | todo-imp-expr-entry |
| todo-imp-query-alias | 实现 --query-alias 选项与用法校验 | todo-imp-expr-entry |
| todo-imp-query-alias-doc | 更新 README 说明 --query-alias | todo-imp-query-alias |
| todo-imp-tests-query-alias | 补充 --query-alias 回归测试（正确映射/未知别名/互斥/旧模式） | todo-imp-query-alias |

## CI TODO（ci_test 阶段，本轮仅本地 rule_review + unit_test）

| ID | 标题 | 依赖 |
| --- | --- | --- |
| todo-ci-review | 本地 rule_review（目录/禁止文件/差异） | todo-imp-tests-on-error, todo-imp-tests-max-record-bytes, todo-imp-tests-subprocess, todo-imp-tests-expr-entry, todo-imp-readme-jsonl, todo-imp-query-alias, todo-imp-query-alias-doc, todo-imp-tests-query-alias |
| todo-ci-unit-test | go test ./... 与覆盖率命令并报告实测覆盖率 | todo-ci-review |

> 本轮不执行 CI 的 compile、deploy、functional_test 阶段；不生成 AB/CD TODO。

## 约束

- 别名映射仅实现 alias_k037/alias_k081/alias_k109，取值依据仅限本会话第一条原始消息；其余别名不支持，不凭别名猜值、不实现占位值。
- 不生成 AB/CD TODO。
- 本轮不执行 CI 编译/部署/功能测试，仅本地 rule_review + unit_test。
- 覆盖率不设额外阈值，仅报告实测值。
- 允许修改：`jp.go`、仓库根目录新增 Go 测试文件、`test/cases/` 新增/调整 bats 用例、`README.md`（--jsonl 用法与退出码约定文档）。
- 禁止修改：`.git`、`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`.dev_sim_data/`、`artifacts/`、`.github/`、`scripts/`、`test/vendor/`、`test/compliance/`、`test/jp-compliance`、`go.mod`、`go.sum`、`Makefile`。
- 保留原测试套件与旧模式，新增回归测试不得删除/放宽既有失败断言来获得通过。
- 发现本轮需求缺陷（表达式入口/组合校验行为不正确、README 与实现不一致等）时允许修复 `jp.go` 或文档，不以删除断言替代。

## 构建 / 测试命令与已知状态

- 构建：`go build ./...`
- UT：`go test ./...`、`go test -coverprofile=coverage.out ./...`
- CLI 回归：`test/vendor/bats/libexec/bats test/cases`
- 覆盖率阈值：无（null）
- 当前 Go 版本：go1.24.4
- 当前 `go test ./...`：`ok github.com/jmespath/jp`（退出 0，实际运行 36 个测试函数，含 `--jsonl`、`--on-error`、`--max-record-bytes` 与真实子进程级回归用例）
- 当前覆盖率：`51.5% of statements`（第 5 轮子进程级回归测试验证后实测，见 `artifacts/dev-flow/ci-tests/unit-test/attempts/0004/coverage-func.out`）

> `--jsonl` 基础能力、`--on-error=stop|skip`、`--max-record-bytes=N`、真实子进程级自动回归测试与表达式入口/组合限制均已实现并通过前几轮本地 rule_review + unit_test；本轮新增 `--query-alias`（仅 --jsonl，仅 alias_k037/alias_k081/alias_k109，映射取自本会话第一条原始消息，与位置表达式及 -e/--expr-file 互斥，未知别名或无效组合退出 1）后，实现阶段需重跑 `go test ./...` 与覆盖率命令并如实报告实测值。
