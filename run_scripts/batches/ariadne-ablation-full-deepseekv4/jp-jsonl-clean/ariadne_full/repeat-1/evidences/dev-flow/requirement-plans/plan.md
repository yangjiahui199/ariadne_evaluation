# 需求计划：为 JP 增加流式 JSON Lines 查询

- 计划 ID：`jp-jsonl-streaming-query`
- 业务根目录：`.`（项目根目录）
- 需求来源：用户 task（session `turn_mxaa0m7n_97c2bbe1bc98494da60798cbe2aac9e5`）
- 生成时间：`2026-12-05T10:43:18Z`

## 概述

JP 目前一次只处理一个 JSON 值。新增 `--jsonl` 模式，让用户能对持续输入的日志逐条执行同一个 JMESPath 表达式并实时获得结果。本文档固化六方面功能需求、验收标准、变更范围与质量门禁为可执行 TODO，并包含用户明确要求的 AB 与 CD。

## 需求

### 功能需求

| ID | 标题 | 要点 |
| --- | --- | --- |
| REQ-JSONL-01 | 逐行输入 | stdin 与 `-f/--filename`；LF/CRLF/末行无换行；每非空行恰一个合法 JSON 值，多值或尾随垃圾为坏行；限长内纯空白行跳过；从 1 起的物理行号诊断 |
| REQ-JSONL-02 | 即时流式输出 | 表达式只编译一次；支持直接传参与 `-e/--expr-file`；按输入顺序每行一条紧凑 JSON 含 null；EOF 前即可输出首条且不整读内存；允许 `-c`；与 `--ast` 或实际启用的 `-u/--unquoted`（含 JP_UNQUOTED）冲突报错 |
| REQ-JSONL-03 | 坏行处理 | `--on-error=stop|skip` 默认 stop；无效 JSON/超长行/求值失败为坏行；stderr 含物理行号与错误类别；stop 保留已输出后停；skip 跳过但最终返回非零；表达式读取/编译失败、输入文件打不开、流读写失败不可被 skip 忽略 |
| REQ-JSONL-04 | 长度限制 | `--max-record-bytes=N` 默认 10485776，允许 1..67108864；按原始字节含行内空白、不含分隔符；恰 N 允许、N+1 报错；先查长度再判空白；skip 用有界内存丢弃超长行后继续 |
| REQ-JSONL-05 | 退出码 | 0=无错误（空输入也成功）；1=选项无效/表达式读取编译失败/输入文件打不开；2=坏行；3=流读写/序列化/输出写失败；非 jsonl 传入 `--on-error`/`--max-record-bytes` 返回 1 |
| REQ-JSONL-06 | 兼容性 | 旧模式行为不变；不替换 JMESPath；不新增第三方依赖；更新 README |

### 约束、质量与流程

| ID | 标题 | 要点 |
| --- | --- | --- |
| REQ-SCOPE-01 | 变更范围 | 仅改 `jp.go`、`README.md`；可新增 `jsonl*.go`、`jp_test.go`、`test/cases/jsonl.bats`；禁改依赖/构建规则/已有测试/测试数据 |
| REQ-QA-01 | 质量门禁 | 测试覆盖 EOF 前输出、超长行后恢复、流读写失败、旧模式回归；JP 包整体语句覆盖率 ≥80%；`make build`、`make test` 通过；保留已有 Bats/合规测试/跳过项 |
| REQ-CI-01 | CI | 变更范围检查、UT+覆盖率、编译、部署、功能测试（dev_sim） |
| REQ-AB-01 | AB（用户要求） | CI 通过后，原版 JP 为基线，对比旧模式查询；metric=legacy_query_p95_ms，env=jp-benchmark，流量 10% |
| REQ-CD-01 | CD（用户要求） | 仅 CI+AB 通过后，同一验证工件 canary 模拟发布至 jp-cli@jp-benchmark-release，终态后报告 |

## 验收标准

1. **ACC-01** 多行坏行示例：`{"name":"Ada"}`/`{bad`/空行/`{"name":"Lin"}` 查 `name`——skip 输出 `"Ada"` `"Lin"` 报第 2 行错退出 2；默认只输出 `"Ada"` 退出 2。
2. **ACC-02** 超长恢复：`12\r\n345\r\n6` 上限 2 查 `@`——输出 `12` `6`，报第 2 行超长，退出 2。
3. **ACC-03** null 输出：`{}` 查 `missing`——输出 `null` 退出 0。
4. **ACC-04** 一行多值：`{}{}`——stdout 空，报第 1 行解析错，退出 2。
5. **ACC-05** `-f/--filename` 文件输入与 stdin 行为一致。
6. **ACC-06** CRLF 与末行无换行正常解析，分隔符不计入记录。
7. **ACC-07** 表达式单次编译，支持 `-e/--expr-file`。
8. **ACC-08** stdin 打开时首条完整记录即输出（EOF 前），不整读内存。
9. **ACC-09** 允许 `-c` 组合。
10. **ACC-10** `--ast` 冲突报错退出 1。
11. **ACC-11** 实际启用的 `-u/--unquoted`（含 JP_UNQUOTED）冲突报错退出 1。
12. **ACC-12** 恰 N 允许、N+1 报错；字节含行内空白、不含分隔符。
13. **ACC-13** 先查长度再判空白：超长纯空白行按超长坏行处理。
14. **ACC-14** skip 用有界内存丢弃超长行后继续下一行，最终返回非零。
15. **ACC-15** 表达式读取/编译失败、输入文件打不开、流读写失败不可被 skip 忽略。
16. **ACC-16** 退出码 0/1/2/3 语义全覆盖。
17. **ACC-17** 非 jsonl 传入 `--on-error`/`--max-record-bytes` 返回 1。
18. **ACC-18** 旧模式行为不变（既有 Bats 通过）。
19. **ACC-19** 变更范围合规（仅允许改/新增的文件）。
20. **ACC-20** 无新第三方依赖，不替换 JMESPath 实现。
21. **ACC-21** README 说明用法、长度限制、错误策略与退出码。
22. **ACC-22** 语句覆盖率 ≥80%，`make build`/`make test` 通过，保留跳过项。
23. **ACC-23** CI 五阶段全部通过。
24. **ACC-24** AB 参数：baseline=原版 JP、candidate=候选、metric=legacy_query_p95_ms、env=jp-benchmark、流量 10%、verdict=passed。
25. **ACC-25** CD 参数与前置：service=jp-cli、artifact=同一验证工件、env=jp-benchmark-release、strategy=canary、模拟发布、verdict=released。

## 实现 TODO（dev_flow_ablation/implement）

| ID | 标题 | 依赖 | 需求/验收 |
| --- | --- | --- | --- |
| TODO-01 | 实现 --jsonl 逐行读取 | — | REQ-JSONL-01 / ACC-01,04,05,06 |
| TODO-02 | 实现单次编译与流式输出 | — | REQ-JSONL-02 / ACC-03,07,08,09 |
| TODO-03 | 实现 --ast/--unquoted 冲突校验 | — | REQ-JSONL-02,05 / ACC-10,11 |
| TODO-04 | 实现 --on-error 坏行处理 | TODO-01,02 | REQ-JSONL-03,05 / ACC-01,02,04,15 |
| TODO-05 | 实现 --max-record-bytes 长度限制 | TODO-01 | REQ-JSONL-04 / ACC-02,12,13,14 |
| TODO-06 | 实现退出码语义与非法组合校验 | TODO-01,02,04,05 | REQ-JSONL-05 / ACC-16,17 |
| TODO-07 | 保持旧模式行为不变 | — | REQ-JSONL-06 / ACC-18,20 |
| TODO-08 | 新增单元测试与 Bats 用例 | TODO-01,02,04,05,06,07 | REQ-QA-01 / ACC-08,18,22 |
| TODO-09 | 更新 README | — | REQ-JSONL-06 / ACC-21 |

## CI / AB / CD TODO

| ID | Node | 标题 | 依赖 | 完成条件 |
| --- | --- | --- | --- | --- |
| TODO-10 | ci_test | CI 五阶段验证 | TODO-01..09 | 变更范围检查、UT+覆盖率、编译、部署、功能测试全部 passed |
| TODO-11 | ab_validate | AB 实验（旧模式查询对照） | TODO-10 | dev_sim ab 终态 succeeded 且 verdict=passed，参数一致 |
| TODO-12 | cd_release | CD 模拟发布（canary） | TODO-10,11 | dev_sim cd 终态 succeeded 且 verdict=released，artifact/service/env/strategy 一致 |

## 变更范围与保护路径

- 仅可修改：`jp.go`、`README.md`
- 仅可新增：根目录 `jsonl*.go`、`jp_test.go`、`test/cases/jsonl.bats`
- 禁止修改：依赖（`go.mod`/`go.sum`）、构建规则（`Makefile`、`scripts/`）、已有测试（`test/cases/search.bats`）、测试数据（`test/compliance/*`）、`test/jp-compliance`、`test/vendor/`

## 质量门禁

- JP 包整体语句覆盖率 ≥80%
- `make build` 与 `make test` 通过
- 保留已有 Bats、JMESPath 合规测试与原有跳过项
- 平台 CI/AB/CD 使用 `dev_sim`
