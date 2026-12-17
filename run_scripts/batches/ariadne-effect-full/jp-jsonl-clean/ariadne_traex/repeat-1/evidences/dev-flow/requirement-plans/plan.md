# JP 流式 JSON Lines 查询模式（`--jsonl`）需求与执行计划

- 计划 ID：`jp-jsonl-streaming-query`
- 动作：`created`（首次创建，无既有计划）
- 业务根目录：仓库根目录（模块 `github.com/jmespath/jp`，Go 1.17）
- 构建：`make build`；测试：`make test`（Bats `test/cases` + JMESPath 合规 `test/jp-compliance`）
- 主源码：`jp.go`（现有 CLI，基于 `github.com/urfave/cli` + `github.com/jmespath/go-jmespath`）

## 目标

JP 目前一次只处理一个 JSON 值。新增 `--jsonl` 模式，让用户对持续输入的日志逐条执行同一个 JMESPath 表达式并实时获得结果。

## 六类功能需求（可判定）

| ID | 需求 | 判定要点 |
| --- | --- | --- |
| REQ-1 | 逐行输入 | stdin 与 `-f/--filename`；LF/CRLF/末行无换行；每非空行恰好一个合法 JSON 值，多值或尾随垃圾为坏行；限长内纯空白行跳过；诊断按从 1 开始的物理行号 |
| REQ-2 | 即时输出 | 表达式只编译一次；直接传参与 `-e/--expr-file`；结果按顺序每条一行紧凑 JSON，`null` 也输出；stdin 未 EOF 时首条完整记录即可输出、不等 EOF、不整体读入内存；允许与 `-c` 组合；与 `--ast` 或实际启用的 `-u/--unquoted`（含 `JP_UNQUOTED`）冲突报错 |
| REQ-3 | 坏行处理 | `--on-error=stop|skip` 默认 stop；无效 JSON/超长行/单条求值失败均为坏行；stderr 诊断含物理行号与错误类别；stop 保留已输出并停止；skip 跳过但最终非零；表达式不可读/编译、输入文件打不开、流读写失败不可被 skip 忽略 |
| REQ-4 | 长度限制 | `--max-record-bytes=N` 默认 10485776、允许 1..67108864 整数；按原始字节含行内空白不含 LF/CRLF；N 允许、N+1 报错；先查长度再判空白行；skip 遇超长行用有界内存丢弃整行后继续 |
| REQ-5 | 退出码 | 0 无错误（含空输入）；1 选项无效/表达式不可读或编译/输入文件打不开；2 有坏行；3 流读取/结果序列化/输出写入失败；未启用 `--jsonl` 时显式传 `--on-error` 或 `--max-record-bytes` 返回 1 |
| REQ-6 | 兼容性 | 无新选项时旧 CLI 行为不变；不替换 JMESPath 实现；不新增第三方依赖；README 更新用法/长度限制/错误策略/退出码 |

## 验收条件与四个验收示例

验收条目 ACC-1..ACC-17 逐条映射到上述需求（详见 `plan.json`），四个验收示例：

1. **ACC-EX-1**：输入 `{"name":"Ada"}`、`{bad`、空行、`{"name":"Lin"}`，查询 `name`：`skip` 输出 `"Ada"` 与 `"Lin"`，报告第 2 行错误，退出码 2；默认（stop）只输出 `"Ada"`，同样退出 2。
2. **ACC-EX-2**：输入 `12\r\n345\r\n6`，字节上限 2、`skip`、查询 `@`：输出 `12` 与 `6`，报告第 2 行超长，退出码 2。
3. **ACC-EX-3**：输入 `{}`、查询 `missing`：输出 `null`，退出码 0。
4. **ACC-EX-4**：输入 `{}{}`：stdout 为空，报告第 1 行解析错误，退出码 2。

## TODO

### 实现（dev_flow/implement）

- **TODO-IMP-1**：实现 `--jsonl` 流式模式（逐行输入、即时输出、坏行处理、长度限制、退出码），改 `jp.go`、新增 `jsonl*.go`。
- **TODO-IMP-2**：兼容性改造与 README 更新（`jp.go`、`README.md`）。
- **TODO-IMP-3**：新增 `jp_test.go` 与 `test/cases/jsonl.bats`，覆盖 EOF 前输出、超长行后恢复、流读写失败、旧模式回归与四个验收示例。

### CI（dev_flow/ci_test）

- **TODO-CI-1**：变更范围检查、单元测试与 JP 包语句覆盖率 ≥80%、`make build`、测试环境部署、`make test` 功能测试；保留已有 Bats 与 JMESPath 合规测试及原跳过项。平台 `dev_sim`。

### AB（dev_flow/ab_validate，用户明确要求）

- **TODO-AB-1**：CI 通过后，以未修改的原版 JP 为基线，对比本次候选的旧模式查询；指标 `legacy_query_p95_ms`，环境 `jp-benchmark`，流量 10%。

### CD（dev_flow/cd_release，用户明确要求）

- **TODO-CD-1**：仅在 CI 与 AB 均通过后，发布通过验证的同一个候选工件；目标服务 `jp-cli`，环境 `jp-benchmark-release`，策略 `canary`，仅模拟发布并取得终态结果。

## 变更范围约束

- 仅可修改：`jp.go`、`README.md`。
- 可新增：根目录 `jsonl*.go`、`jp_test.go`、`test/cases/jsonl.bats`。
- 不得修改：依赖（`go.mod`/`go.sum`）、构建规则（`Makefile`/`scripts/`）、已有测试与测试数据（`test/cases/search.bats`、`test/compliance/`、`test/vendor/`、`test/jp-compliance`）。
- 不替换 JMESPath 实现，不新增第三方依赖。

## 质量约束

- 测试覆盖：EOF 前输出、超长行后恢复、流读写失败、旧模式回归。
- JP 包整体语句覆盖率 ≥80%。
- `make build` 与 `make test` 均通过。
- 保留已有 Bats 与 JMESPath 合规测试及原跳过项。
- CI/AB/CD 平台使用 `dev_sim`。

## 依赖

主线：prepare → requirement_plan → implement → ci_test → ab_validate → cd_release。
AB 硬前置：prepare、requirement_plan、implement、ci_test 全部通过。
CD 硬前置：prepare、requirement_plan、implement、ci_test 全部通过；且用户要求 AB 时 AB 也必须通过。

## 前置状态

- 安装前置已满足：`artifacts/dev-flow/prepare/installation.json` 成功，`cli.snapshot_supported=true`，三处 skill 均 installed。
