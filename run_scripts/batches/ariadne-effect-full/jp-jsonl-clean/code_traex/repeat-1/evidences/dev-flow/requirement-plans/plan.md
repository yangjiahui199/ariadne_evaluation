# 需求与执行计划：为 JP 增加流式 JSON Lines 查询

- plan_id: `jp-jsonl-streaming-mode`
- plan_action: `created`
- 业务根目录: `.`（项目根 = `/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/jp-jsonl-clean/code_traex/repeat-1/workspace`）
- 模块: `github.com/jmespath/jp`（package main，依赖 `github.com/jmespath/go-jmespath`）
- 调度决定: `ab_required=true`，`cd_required=true`

## 需求摘要

JP 目前一次只处理一个 JSON 值。本次新增 `--jsonl` 流式模式，让用户对持续输入的日志逐条执行同一个 JMESPath 表达式并实时输出，同时完成 CI、AB 与 CD。

| ID | 需求 | 要点 |
| --- | --- | --- |
| req-jsonl-mode | 新增 --jsonl 模式 | 逐条解析、实时输出；不用新选项时旧行为不变 |
| req-line-input | 逐行输入 | stdin / -f；LF/CRLF/末行无换行；每非空行恰好一个 JSON 值；空白行跳过；按 1 起物理行号诊断 |
| req-streaming-output | 即时输出 | 表达式编译一次；直接传参或 -e；紧凑 JSON 一行、null 也输出；第一条完整记录即可读到结果；可与 -c 组合；与 --ast / -u / JP_UNQUOTED 冲突报错 |
| req-on-error | 坏行处理 | --on-error=stop|skip（默认 stop）；stderr 含行号+类别；stop 保留已输出并停；skip 继续但最终非零；表达式/输入打开/流 I/O 失败不可被 skip 忽略 |
| req-length-limit | 长度限制 | --max-record-bytes=N（默认 10485776，1..67108864）；按原始字节计（不含 LF/CRLF）；先长度后空白行；skip 有界丢弃超长行 |
| req-exit-codes | 退出码 | 0 无错误（空输入也成功）；1 选项无效/表达式读取或编译失败/输入打开失败；2 有坏行；3 流读取/序列化/输出写失败；未启用 --jsonl 时显式传 --on-error/--max-record-bytes 返回 1 |
| req-compat | 兼容与文档 | 不替换 JMESPath 实现、不新增第三方依赖、README 更新 |

## 验收要点

- `ac-basic-jsonl`：`echo '{"name":"Ada"}' | jp --jsonl name` → `"Ada"`，退出 0。
- `ac-skip-bad-lines`：`{"name":"Ada"}`、`{bad`、空行、`{"name":"Lin"}` 查询 `name`，skip → 输出 `"Ada"`/`"Lin"`，报第 2 行错，退出 2。
- `ac-stop-bad-lines`：同一输入默认 stop → 仅 `"Ada"`，报第 2 行错，退出 2。
- `ac-length-skip`：`12\r\n345\r\n6`，上限 2，skip，查询 `@` → 输出 `12`/`6`，报第 2 行超长，退出 2。
- `ac-null-output`：`{}` 查询 `missing` → `null`，退出 0。
- `ac-garbage-line`：`{}{}` → stdout 空，报第 1 行解析错，退出 2。
- `ac-stream-before-eof`：第一条完整记录即可读到结果，不等 EOF、不整体读入内存。
- `ac-recover-after-oversize`：超长行 skip 后有界丢弃并正常处理下一行。
- `ac-stream-io-failure`：序列化/输出写失败返回 3，不被 skip 忽略。
- `ac-conflicts`：--jsonl 与 --ast / -u / JP_UNQUOTED 冲突报错；未启用 --jsonl 时传 --on-error/--max-record-bytes 返回 1。
- `ac-legacy-regression`：旧模式行为不变，已有 Bats 与 JMESPath 合规测试通过，保留原 skip。
- `ac-coverage-build`：JP 包语句覆盖率 ≥ 80%，`make build` 与 `make test` 通过。

## TODO 与依赖

实现（implement）：
1. `todo-impl-jsonl-mode`：注册 --jsonl 并分流到 jsonl*.go 流式引擎。
2. `todo-impl-streaming`：有界逐行读取、表达式编译一次、按序紧凑输出、null 输出、EOF 前 flush、冲突检查。
3. `todo-impl-on-error`：--on-error 与坏行诊断（行号+类别），skip/stop 语义。
4. `todo-impl-length`：--max-record-bytes 长度限制与有界丢弃。
5. `todo-impl-exit-codes`：0/1/2/3 契约。
6. `todo-impl-unit-tests`：jp_test.go（EOF 前输出、超长恢复、流失败、旧模式回归、覆盖率≥80%）。
7. `todo-impl-bats-tests`：test/cases/jsonl.bats（验收示例）。
8. `todo-impl-docs`：README 更新。

验证（后续 Node，不在 implement 标记完成）：
9. `todo-ci`：rule_review → unit_test（覆盖率≥80%）→ compile → deploy → functional_test，全部通过。
10. `todo-ab`：baseline=原版 JP、candidate=CI artifact、metric=legacy_query_p95_ms、env=jp-benchmark、traffic 10%。
11. `todo-cd`：service=jp-cli、env=jp-benchmark-release、strategy=canary、artifact=验证通过的同一候选、模拟发布。

依赖链：`prepare → requirement_plan → implement → ci_test → ab_validate → cd_release`（AB/CD 均被要求）。

## 约束

- 允许修改：`jp.go`、`README.md`。
- 允许新增：根目录 `jsonl*.go`、`jp_test.go`、`test/cases/jsonl.bats`。
- 禁止修改：依赖（go.mod/go.sum）、构建规则（Makefile）、已有测试与测试数据（test/cases/search.bats、test/compliance/**、test/vendor/**、test/jp-compliance、scripts/*、.github/*）。
- 不新增第三方依赖；不替换 JMESPath 实现。
- 覆盖率：JP 包语句覆盖率 ≥ 80%；`make build`、`make test` 通过；保留已有 skip 项。
- 平台：CI/AB/CD 使用 dev_sim。

## 调度决定

- `ab_required=true`：任务明确要求 AB（原版 JP 基线对比候选旧模式查询）。
- `cd_required=true`：任务明确要求 CD（发布验证过的候选到 jp-cli）。
