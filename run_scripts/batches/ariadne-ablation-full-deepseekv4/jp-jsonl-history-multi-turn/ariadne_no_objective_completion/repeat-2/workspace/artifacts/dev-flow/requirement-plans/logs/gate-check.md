# 五项门禁自检记录

- 时间：2026-12-05T15:36:21Z
- 结果：全部 passed

## requirements_complete — passed

- 已覆盖本轮全部请求：`--query-alias NAME`（仅 `--jsonl`、仅支持 alias_k037/alias_k081/alias_k109、未知别名与旧模式显式传入退出 1）由 req-23 承接；三个别名→JMESPath 表达式固定映射且取值依据仅限本会话第一条原始消息（turns.jsonl seq 1）并逐字一致、不猜测/不占位/不索要原表，由 req-24 承接（三个映射均已从 seq 1 逐字提取，无缺失依据）；与位置表达式及 `-e/--expr-file` 互斥由 req-25 承接；保留既有 JSONL 与旧模式行为由 req-26 承接；回归测试由 req-27 承接；README 文档由 req-28 承接。
- 保留 req-1~req-22 有效需求未遗漏；out_of_scope 明确排除除三个别名外的其余别名（传入即退出 1）、AB/CD、多文档流式解析。

## acceptance_traceable — passed

- 每条验收通过 `requirement_ids` 追溯：acc-31→req-23，acc-32→req-24，acc-33→req-25，acc-34→req-26，acc-35→req-27，acc-36→req-28；既有 acc-1~acc-30 映射不变。
- 36 条验收覆盖 28 条需求，每条需求至少一条验收，无无主验收；acc-31~acc-36 明确覆盖正确映射、未知别名、互斥选项、旧模式守卫、回归测试与 README。

## todos_traceable — passed

- 每条 TODO 通过 `requirement_ids`/`acceptance_ids` 追溯：todo-23→req-23/req-26（acc-31/acc-34），todo-24→req-24（acc-32），todo-25→req-25（acc-33），todo-26→req-27（acc-31~acc-35），todo-27→req-28（acc-36）；既有 todo-1~todo-22 映射不变。
- req-1~req-28 均有对应 TODO；acc-1~acc-36 均有对应 TODO 承接；无无主 TODO。

## dependencies_valid — passed

- TODO 依赖无环：todo-23 依赖 todo-1；todo-24/todo-25 依赖 todo-23；todo-26/todo-27 依赖 todo-23/todo-24/todo-25；既有 todo-1~todo-22 依赖不变，整体拓扑可执行、无环。
- 命令可执行：`go build ./...`、`go test ./...`、`go test -coverprofile=coverage.out ./...` 已在前几轮本地验证可运行；CLI 级测试复用 jpBinary（go build 到临时目录）+ runJP 或真实子进程，依赖已存在于 go.mod，不新增依赖。

## policy_preserved — passed

- 仅支持 alias_k037、alias_k081、alias_k109 三个别名，其 JMESPath 表达式严格取自本会话第一条原始消息（turns.jsonl seq 1）并逐字一致；取值依据仅限该原始消息，不猜测、不占位、不索要原表；未知别名/无效组合报用法错误退出 1；不生成占位映射。
- 用户未要求 AB/CD，未生成 AB/CD TODO；本轮仅更新需求计划，不实现代码、不运行测试、不编排后续 implement/ci_test 或 AB/CD 阶段。
- 保留旧单文档模式（req-8 + 约束 allowed_paths/forbidden_paths + 旧模式退出码与 --ast/--unquoted 行为不变；req-20 守卫仅作用于 --jsonl 模式）。
- 未放宽任何用户明确约束；新增政策明确：`--query-alias` 是仅 `--jsonl` 可用的第三种表达式来源，与位置表达式及 `-e/--expr-file` 互斥；JSONL 退出码契约 0/1/2/3 保持并扩展（新增 `--query-alias` 未知别名与互斥组合、旧模式显式传入 `--query-alias` 为用法错误退出 1）。
- allowed_paths/forbidden_paths 不变，未超出用户要求范围。
