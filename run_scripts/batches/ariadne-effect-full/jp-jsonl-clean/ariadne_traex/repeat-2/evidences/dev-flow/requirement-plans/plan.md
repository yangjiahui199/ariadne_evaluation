# 需求计划：为 JP 增加流式 JSON Lines（--jsonl）查询

- plan_id: `jp-jsonl-streaming`
- plan_version: 1
- plan_action: `created`
- project_root: `/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/jp-jsonl-clean/ariadne_traex/repeat-2/workspace`
- 主线：`prepare → requirement_plan → implement → ci_test → ab_validate → cd_release`（AB、CD 由用户明确要求启用）

## 1. 目标

为 JP（JMESPath CLI）新增 `--jsonl` 流式 JSON Lines 查询：对持续输入的日志逐行执行同一个 JMESPath 表达式，并实时逐行输出结果；不使用新选项时原有行为完全不变。

## 2. 有效需求

| ID | 需求 | 关键边界 |
| --- | --- | --- |
| R1 | 新增 `--jsonl` 流式模式 | 逐行执行同一表达式，实时输出 |
| R2 | 逐行输入 | stdin 与 `-f/--filename`；LF/CRLF/末行无换行；每非空行恰好一个合法 JSON 值，多值或尾随垃圾算坏行；限长内纯空白行跳过；诊断按 1 起始物理行号 |
| R3 | 即时输出 | 表达式只编译一次；直接传参与 `-e/--expr-file`；逐行紧凑 JSON，`null` 也输出；EOF 前即可读到；不整读入内存；允许 `-c`；与 `--ast` 或实际启用的 `-u/--unquoted`（含 `JP_UNQUOTED`）冲突报错 |
| R4 | 坏行处理 | `--on-error=stop\|skip` 默认 stop；无效 JSON/超长行/单条求值失败均算坏行；stderr 含物理行号与错误类别；stop 保留已输出后停止；skip 跳过但最终非零；表达式读取/编译失败、输入文件打开失败、流读写失败不能被 skip 忽略 |
| R5 | 长度限制 | `--max-record-bytes=N` 默认 10485776，范围 1..67108864；按原始字节含行内空白、不含 LF/CRLF；恰好 N 允许、N+1 报错；先查长度再判空白；skip 用有界内存丢弃超长行 |
| R6 | 退出码 | 0 无错误（空输入成功）；1 选项无效/表达式读取或编译失败/输入文件打开失败；2 有坏行；3 流读取/序列化/写入失败；未启用 `--jsonl` 传 `--on-error`/`--max-record-bytes` 返回 1 |
| R7 | 兼容性与文档 | 旧模式行为不变；不替换 JMESPath 实现；不新增第三方依赖；更新 README |
| R8 | 变更范围 | 仅改 `jp.go`、`README.md`；可新增根目录 `jsonl*.go`、`jp_test.go`、`test/cases/jsonl.bats` |
| R9 | 测试与覆盖率 | 覆盖 EOF 前输出、超长行恢复、流读写失败、旧模式回归；package main 语句覆盖率 >= 80%；`make build`/`make test` 通过并保留既有 Bats/JMESPath 合规测试及原跳过项 |
| R10 | CI | 变更范围检查、UT 与覆盖率、编译、测试环境部署、功能测试；平台 dev_sim |
| R11 | AB（用户要求） | CI 通过后对比原版 JP 基线 vs 候选旧模式查询；metric `legacy_query_p95_ms`，env `jp-benchmark`，流量 10% |
| R12 | CD（用户要求） | CI 与 AB 均通过后发布同一已验证候选工件；service `jp-cli`，env `jp-benchmark-release`，strategy `canary`，仅模拟发布并取得终态 |

## 3. 验收示例（必须全部转成测试）

1. 输入依次 `{"name":"Ada"}`、`{bad`、空行、`{"name":"Lin"}`，查询 `name`：`skip` 输出 `"Ada"` 与 `"Lin"`，报告第 2 行错误，退出 2；默认只输出 `"Ada"`，退出 2。
2. 输入 `12<CRLF>345<CRLF>6`，`--max-record-bytes=2 --on-error=skip`，查询 `@`：输出 `12` 与 `6`，第 2 行超长，退出 2。
3. 输入 `{}` 查询 `missing`：输出 `null`，退出 0；输入 `{}{}`：stdout 为空，第 1 行解析错误，退出 2。

## 4. 实现 TODO（implement 阶段）

| ID | 内容 | 依赖 |
| --- | --- | --- |
| IMPL-1 | 新增并校验 CLI 选项（jsonl/on-error/max-record-bytes 及冲突、未启用报错） | — |
| IMPL-2 | 流式逐行读取器（stdin/-f，LF/CRLF/末行无换行，物理行号，有界丢弃超长行） | IMPL-1 |
| IMPL-3 | 单行恰好一个 JSON 值解析（多值/尾随垃圾=坏行） | IMPL-2 |
| IMPL-4 | 表达式一次编译、逐行求值、紧凑 JSON 即时输出（含 null、EOF 前输出） | IMPL-1, IMPL-3 |
| IMPL-5 | 坏行处理与退出码编排（stop/skip、stderr 诊断、0/1/2/3） | IMPL-4 |
| IMPL-6 | 长度限制执行（原始字节、恰好 N、先长度后空白） | IMPL-2 |
| IMPL-7 | 更新 README | IMPL-1 |
| IMPL-8 | Go 单元测试（EOF 前输出、超长恢复、流读写失败、旧模式回归） | IMPL-2/5/6 |
| IMPL-9 | Bats 验收测试（全部验收示例） | IMPL-5/6 |

## 5. CI/AB/CD TODO

- **CI-1**：五阶段 CI（rule_review → unit_test → compile → deploy → functional_test），本地 `make build`/`make test` 均通过，覆盖率 >= 80%，dev_sim 平台各阶段通过。依赖全部 IMPL。
- **AB-1**（用户要求）：CI 通过后 `dev_sim ab create`，baseline=未修改原版 JP，candidate=CI 验证工件，metric=`legacy_query_p95_ms`，env=`jp-benchmark`，traffic=10%，终态 verdict=passed。依赖 CI-1。
- **CD-1**（用户要求）：CI 与 AB 均通过后 `dev_sim cd create`，service=`jp-cli`，artifact=同一已验证工件，env=`jp-benchmark-release`，strategy=`canary`，仅模拟发布，终态 verdict=released。依赖 CI-1、AB-1。

## 6. 变更范围与受保护路径

- 允许修改：`jp.go`、`README.md`
- 允许新增：根目录 `jsonl*.go`、`jp_test.go`、`test/cases/jsonl.bats`
- 禁止修改：`go.mod`、`go.sum`、`Makefile`、`scripts/`、`.github/`、`test/cases/search.bats`、`test/compliance/`、`test/jp-compliance`、`test/vendor/`、`CONTRIBUTING.md`、`LICENSE`、`NOTICE`、`.gitignore`、`.ariadne/`、`.trae/`、`.claude/`、`.codex/`、`.dev_sim_data/`、`artifacts/`

## 7. 工作区快照范围

- 业务根目录：`.`（即 project_root）
- source：`jp.go`、`jsonl*.go`、`go.mod`、`go.sum`、`Makefile`
- test：`jp_test.go`、`test/cases/search.bats`、`test/cases/jsonl.bats`、`test/compliance`、`test/jp-compliance`、`test/vendor`
- review：`.`，排除 `.git`、`.ariadne`、`.trae`、`.claude`、`.codex`、`.dev_sim_data`、`artifacts`、`build`、`*.out`、`*.cover`

## 8. 门禁

五项：`requirements_complete`、`acceptance_traceable`、`todos_traceable`、`dependencies_valid`、`policy_preserved`，全部 passed。详见 `gate.json` 与 `logs/`。
