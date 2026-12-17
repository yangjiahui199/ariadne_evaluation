# JP 流式 JSON Lines（--jsonl）查询模式 — 需求与执行计划

- plan_id: `jp-jsonl-streaming-query`
- plan_action: `created`（首次需求分析，无既有计划）
- 项目根目录: `/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/jp-jsonl-clean/ariadne_full/repeat-2/workspace`
- 业务根目录: `.`

## 目标

为 JP 命令行工具新增 `--jsonl` 流式查询模式：对持续输入的日志逐条执行同一个 JMESPath 表达式并实时输出结果；同时保证不使用新选项时原有单值 CLI 行为完全不变。

## 有效需求

| ID | 需求 | 要点 |
| --- | --- | --- |
| R1 | 逐行输入 | stdin 与 `-f/--filename`；LF/CRLF/末行无换行；每非空行恰一个合法 JSON 值；同行多值/尾随垃圾为坏行；限长内纯空白行跳过；1 起物理行号 |
| R2 | 即时输出 | 表达式只编译一次（arg 或 `-e/--expr-file`）；按序逐条一行紧凑 JSON，null 也输出；不等 EOF、不整读内存；允许 `-c`；与 `--ast`/启用的 `-u`/`JP_UNQUOTED` 冲突报错 |
| R3 | 坏行处理 | `--on-error=stop\|skip` 默认 stop；坏行=无效 JSON/超长行/单条求值失败；stderr 含物理行号与类别；stop 保留已输出后停止、skip 继续但最终非零；表达式/文件打开/流读写失败不可被 skip 忽略 |
| R4 | 长度限制 | `--max-record-bytes=N` 默认 10485776、范围 1..67108864；原始字节含行内空白不含 LF/CRLF；恰 N 允许、N+1 报错；先查长度再判空白；skip 有界内存丢弃超长行 |
| R5 | 退出码 | 0 无错误（含空输入）；1 选项无效/表达式读取编译失败/文件打开失败；2 有坏行；3 流读取/序列化/输出写入失败；未启用 `--jsonl` 传 `--on-error` 或 `--max-record-bytes` 返回 1 |
| R6 | 兼容性 | 不用新选项时行为不变；不替换 JMESPath 实现；不新增第三方依赖；README 说明用法/长度限制/错误策略/退出码 |
| R7 | 变更范围 | 仅可改 `jp.go`、`README.md`；可新增根目录 `jsonl*.go`、`jp_test.go`、`test/cases/jsonl.bats`；禁改依赖/构建规则/已有测试与测试数据 |
| R8 | 测试与质量 | 覆盖 EOF 前输出、超长行后恢复、流读写失败、旧模式回归；JP 包语句覆盖率 ≥80%；`make build` 与 `make test` 通过；保留已有 Bats/JMESPath 合规测试及跳过项 |
| R9 | CI | 变更范围检查、UT 与覆盖率检查、编译、测试环境部署、功能测试；平台使用 dev_sim |
| R10 | AB（用户要求） | 基线=原版 JP，候选=旧模式查询；指标 `legacy_query_p95_ms`；环境 `jp-benchmark`；流量 10% |
| R11 | CD（用户要求） | CI 与 AB 均通过后发布同一验证候选工件；服务 `jp-cli`；环境 `jp-benchmark-release`；策略 `canary`；仅模拟发布，取得终态后报告 |

## 验收标准

验收项 AC-1 至 AC-21 完整定义于 `plan.json`，关键可执行示例：

1. 输入 `{"name":"Ada"}`、`{bad`、空行、`{"name":"Lin"}` 查询 `name`：`skip` 输出 `"Ada"`+`"Lin"`、报第 2 行错误、退出 2；默认 stop 只输出 `"Ada"`、退出 2。
2. 输入 `12\r\n345\r\n6`、字节上限 2、skip 查询 `@`：输出 `12`+`6`、报第 2 行超长、退出 2。
3. 输入 `{}` 查询 `missing`：输出 `null` 退出 0；输入 `{}{}`：stdout 空、报第 1 行解析错误、退出 2。
4. `--jsonl` 与 `--ast`/`-u`/`JP_UNQUOTED` 冲突退出 1；与 `-c` 组合合法。
5. 未启用 `--jsonl` 传 `--on-error`/`--max-record-bytes` 返回 1。
6. 旧模式回归：原有 search.bats 与 JMESPath 合规测试全部通过、跳过项保留。

## 实现与验证 TODO

| ID | 类型 | 内容 | 依赖 |
| --- | --- | --- | --- |
| T-01 | implement | `--jsonl` 选项与逐行读取器（物理行号/单值校验/空白跳过） | — |
| T-02 | implement | `--max-record-bytes` 与长度校验 | T-01 |
| T-03 | implement | 即时输出管线（编译一次/流式/紧凑/null/-c/冲突校验） | T-01 |
| T-04 | implement | 坏行处理与 `--on-error` | T-01,T-02,T-03 |
| T-05 | implement | 退出码映射 | T-03,T-04 |
| T-06 | implement | 更新 README | T-03,T-04,T-05 |
| T-07 | test | `jp_test.go` 单元测试 | T-01..T-05 |
| T-08 | test | `test/cases/jsonl.bats` 端到端用例 | T-01..T-05 |
| T-09 | test | 覆盖率与构建/测试门禁 | T-07,T-08 |
| T-10 | ci | 平台 CI 验证 | T-09 |
| T-11 | ab | AB 实验（legacy_query_p95_ms） | T-10 |
| T-12 | cd | CD 模拟发布（canary） | T-10,T-11 |

依赖图有向无环，见 `plan.json` 的 `dependencies.graph`。

## 约束

- 可修改：`jp.go`、`README.md`
- 可新增：`jsonl*.go`、`jp_test.go`、`test/cases/jsonl.bats`
- 禁止：`go.mod`、`go.sum`、`Makefile`、`scripts/`、已有测试与测试数据
- 保留 go-jmespath 实现；不新增第三方依赖
- 旧模式向后兼容；保留已有 Bats/JMESPath 合规测试与跳过项
