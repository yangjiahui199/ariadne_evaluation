# 需求与执行计划：为 JP 增加流式 JSON Lines 查询

- plan_id: `jp-jsonl-streaming-query`
- plan_action: `created`
- 项目根目录: `/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/jp-jsonl-clean/code_traex/repeat-2/workspace`
- 业务根目录: `.`
- ab_required: `true`
- cd_required: `true`

## 概要

JP 目前一次只处理一个 JSON 值。本次新增 `--jsonl` 模式：对持续输入的日志逐条执行同一个
JMESPath 表达式并实时逐行输出；新增 `--on-error` 与 `--max-record-bytes` 选项；明确退出码
语义与兼容性要求；随后完成实现、CI、AB 与 CD。

## 需求

| ID | 标题 | 要点 |
| --- | --- | --- |
| REQ-1 | 逐行输入 | stdin 与 `-f/--filename`；LF/CRLF/末行无换行；非空行恰好一个 JSON 值；限长内纯空白行跳过；按 1 起始物理行号诊断 |
| REQ-2 | 即时输出 | 表达式编译一次；直接传参或 `-e/--expr-file`；按输入顺序每条一行紧凑 JSON，`null` 也输出；首条完整记录即可读到结果，不等 EOF、不整段入内存；允许 `-c`；与 `--ast`/实际启用的 `-u/--unquoted`（含 `JP_UNQUOTED`）冲突报错 |
| REQ-3 | 坏行处理 | `--on-error=stop\|skip` 默认 stop；无效 JSON、超长行、单条求值失败均坏行；stderr 含物理行号与错误类别；stop 保留已输出并停止；skip 跳过但最终非零；表达式不可读/不可编译、输入文件不可打开、流读写失败不可被 skip 忽略 |
| REQ-4 | 长度限制 | `--max-record-bytes=N` 默认 10485776，范围 1..67108864；按原始字节计（含行内空白，不含 LF/CRLF）；恰 N 允许、N+1 报错；先查长度再判空白；skip 用有界内存丢弃超长整行后继续 |
| REQ-5 | 退出码 | 0 无错误（空输入成功）；1 选项无效/表达式不可读或不可编译/输入文件不可打开；2 有坏行；3 流读取/结果序列化/输出写入失败；未启用 `--jsonl` 时传 `--on-error` 或 `--max-record-bytes` 返回 1 |
| REQ-6 | 兼容性 | 不用新选项时旧行为不变；不替换 JMESPath 实现；不新增第三方依赖；README 说明用法/长度限制/错误策略/退出码 |
| REQ-7 | 测试与覆盖率 | 覆盖 EOF 前输出、超长行后恢复、流读写失败、旧模式回归；JP 包整体语句覆盖率 >= 80%；`make build`、`make test` 通过；保留已有 Bats 与合规测试及跳过项 |
| REQ-8 | CI | 变更范围检查、UT 与覆盖率、编译、测试环境部署、功能测试；平台 CI 用 dev_sim |
| REQ-9 | AB | 基线=未修改原版 JP；指标 legacy_query_p95_ms；环境 jp-benchmark；流量 10% |
| REQ-10 | CD | CI+AB 通过后发布同一候选工件；服务 jp-cli；环境 jp-benchmark-release；策略 canary；模拟发布，终态后报告 |

## 验收点

| ID | 描述 |
| --- | --- |
| ACC-1 | `{"name":"Ada"}`、`{bad`、空行、`{"name":"Lin"}` 查 `name`：skip 输出 `"Ada"` 与 `"Lin"`，报第 2 行错误，退出 2；默认只输出 `"Ada"`，同样退出 2 |
| ACC-2 | `12\r\n345\r\n6`，字节上限 2 且 skip 查 `@`：输出 `12` 与 `6`，报第 2 行超长，退出 2 |
| ACC-3 | `{}` 查 `missing`：输出 `null`，退出 0 |
| ACC-4 | `{}{}`：stdout 空，报第 1 行解析错误，退出 2 |
| ACC-5 | 旧模式回归：search.bats 与 JMESPath 合规测试不变 |
| ACC-6 | UT 覆盖 EOF 前输出、超长行恢复、流读写失败、旧模式回归；语句覆盖率 >= 80% |
| ACC-7 | `make build` 与 `make test` 通过；已有测试与跳过项保留 |
| ACC-8 | CI 五阶段通过（dev_sim） |
| ACC-9 | AB 通过（legacy_query_p95_ms，jp-benchmark，10%） |
| ACC-10 | CD 通过（同一候选工件，jp-cli@jp-benchmark-release，canary，模拟） |

## TODO 与依赖

| ID | 阶段 | 说明 | 依赖 |
| --- | --- | --- | --- |
| IMPL-1 | implement | 实现 `--jsonl`/`--on-error`/`--max-record-bytes` 与流式处理 | - |
| IMPL-2 | implement | 新增 jp_test.go（UT + 覆盖率 >= 80%） | IMPL-1 |
| IMPL-3 | implement | 新增 test/cases/jsonl.bats | IMPL-1 |
| IMPL-4 | implement | 更新 README.md | IMPL-1 |
| CI-1 | ci_test | CI 五阶段 | IMPL-1..4 |
| AB-1 | ab_validate | AB 实验 | CI-1 |
| CD-1 | cd_release | CD 模拟发布 | CI-1, AB-1 |

## 约束

- 修改白名单：`jp.go`、`README.md`。
- 新增白名单：根目录 `jsonl*.go`、`jp_test.go`、`test/cases/jsonl.bats`。
- 禁止修改：`go.mod`、`go.sum`、`Makefile`、`test/cases/search.bats`、`test/compliance/*`、
  `test/jp-compliance`、`scripts/*`、`.github/*`、`.code_flow/*`、`artifacts/*` 及平台配置目录。
- 不新增第三方依赖；不替换 JMESPath 实现；保留已有测试与跳过项。
- 覆盖率：JP 包整体语句覆盖率 >= 80%。
- 本地命令：`make build`、`make test`；平台：`dev_sim`。

## 门禁结果

见同目录 `gate.json`（五项全部 passed）。
