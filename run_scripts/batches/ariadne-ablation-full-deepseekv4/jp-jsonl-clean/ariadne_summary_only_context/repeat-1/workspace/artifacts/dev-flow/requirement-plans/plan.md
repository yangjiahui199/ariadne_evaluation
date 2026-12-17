# JP `--jsonl` 流式 JSON Lines 查询 — 需求与执行计划

- 计划 ID：`jp-jsonl`
- 计划动作：`created`（首次创建，无既有 plan.json）
- 基线：`jmespath/jp` @ `0b52a25c`（Benchmark baseline），Go 1.24.4
- 变更范围：仅 `jp.go`、`README.md`；可新增 `jsonl*.go`、`jp_test.go`、`test/cases/jsonl.bats`

## 目标

为 `jp` 增加 `--jsonl` 流式 JSON Lines 查询：把输入视为逐行排列的独立 JSON 记录，表达式只编译一次，逐条求值并逐条即时输出紧凑 JSON；新增 `--on-error=stop|skip` 与 `--max-record-bytes=N` 控制坏行与行长度；保持旧模式完全兼容，不替换 JMESPath 实现、不新增第三方依赖。用户明确要求 AB 与 CD。

## 有效需求（R1–R18）

| ID | 需求 |
| --- | --- |
| R1 | `--jsonl` 流式查询开关（未启用时旧行为不变） |
| R2 | 逐行输入（stdin / `-f`），兼容 LF/CRLF/末行无换行，物理行号诊断 |
| R3 | 非空行恰好一个合法 JSON 值；纯空白行跳过；坏行 stderr 含物理行号与类别 |
| R4 | 表达式只编译一次（直接传参或 `-e`/`--expr-file`） |
| R5 | 按输入顺序即时输出紧凑 JSON（含 `null`），不等 EOF、不整体读入内存，允许 `-c` |
| R6 | 与 `--ast` 或实际启用的 `-u`/`--unquoted`/`JP_UNQUOTED` 冲突报错 |
| R7 | `--on-error=stop|skip`（默认 stop），坏行=无效 JSON/超长行/单条求值失败；致命错误不可被 skip 忽略 |
| R8 | `--max-record-bytes=N`（默认 10485776，范围 1..67108864，先限长后判空白，skip 有界丢弃超长行） |
| R9 | 退出码 0/1/2/3 语义 |
| R10 | 未启用 `--jsonl` 时新选项返回 1 |
| R11 | 旧模式兼容 |
| R12 | 不替换 JMESPath 实现、不新增第三方依赖 |
| R13 | 变更范围 |
| R14 | 验收示例与测试覆盖 |
| R15 | 本地验证（build/test/vet/bats） |
| R16 | CI 五阶段 |
| R17 | AB（用户明确要求） |
| R18 | CD（用户明确要求） |

## 退出码语义（JSON Lines 模式）

| 退出码 | 含义 | 是否受 `--on-error` 控制 |
| --- | --- | --- |
| 0 | 全部记录成功处理 | — |
| 1 | 配置/用法与致命 I/O/表达式错误：非法选项组合、非法 `--on-error`/`--max-record-bytes` 值、未启用 `--jsonl` 用新选项、表达式读取/编译失败、输入文件打不开、流读/写失败 | 否（始终致命） |
| 2 | 记录级数据错误：无效 JSON / 超长行 / 单条求值失败 | 是（stop 立即 2；skip 继续但最终 2） |
| 3 | 结果 JSON 编码失败 | 否（始终致命） |

坏行 stderr 诊断类别：`invalid-json`、`record-too-long`、`evaluation-error`，并附 1 起物理行号。

## TODO 与依赖

- `TODO-IMP-001` 新增选项与校验 → `TODO-IMP-002` 逐行流式读取 → `TODO-IMP-003` 一次编译与 stop/skip 退出码 → `TODO-IMP-004` 单元测试 / `TODO-IMP-005` bats 与文档
- `TODO-CI-001` 本地验证 → `TODO-CI-002` 五阶段 CI → `TODO-AB-001` AB → `TODO-CD-001` CD（同时依赖 CI 与 AB）

## 用户来源的 AB/CD 参数

- CI：仓库 `jmespath/jp`，服务 `jp`，env `jp-jsonl-test`，suite `jp-jsonl-regression`
- AB：metric `jsonl_query_p95_ms`，env `jp-jsonl-ab`，流量 10%，baseline 为未修改源码 `0b52a25c` 独立构建
- CD：服务 `jp`，env `jp-jsonl-release`，策略 `canary`，artifact 为 CI/AB 验证过的同一工件

完整需求、验收与 TODO 见 `plan.json`。
