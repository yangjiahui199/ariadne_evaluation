# 需求与执行计划（main）

- plan_action: `created`（首次创建主计划）
- status: `active`
- ab_required: `true`（用户明确要求）
- cd_required: `true`（用户明确要求）

## 摘要

在 JP（`github.com/jmespath/jp`）CLI 中实现并交付 `--jsonl` 逐行 JSON 处理模式及其错误策略、长度限制、表达式入口、文档与历史别名，并对最新候选执行一轮完整本地门禁 + 模拟 CI + AB + CD 交付。

功能需求来自本会话 turn 2..8；turn 9 仅新增最终交付验证（本地门禁 + CI + AB + CD）与约束，不新增功能。

## 需求分组

| 分组 | 需求 | 来源 |
| --- | --- | --- |
| JSONL 基础 | R-001..R-013（--jsonl、逐行输入、紧凑顺序输出含 null、空白行计行、LF/CRLF/末行无换行、空输入、表达式一次编译、流式输出、坏 JSON、保留旧模式、测试、review/UT/覆盖率） | turn 2 |
| --on-error | R-014..R-019（stop/skip、四类记录错误物理行号、stop/skip 语义、流错误 3、退出码 0/1/2/3） | turn 3 |
| --max-record-bytes | R-020..R-027（默认 1048576、1..67108864、原始字节不含行尾、N/N+1、空白行先查长、stop/skip 超长、非法 N、旧模式显式传入退出 1） | turn 4 |
| 子进程回归 | R-028..R-031（流式首条输出、skip 超长恢复、子进程/临时文件治理、保留测试） | turn 5 |
| 表达式入口与文档 | R-032..R-037（位置表达式、-e/--expr-file、冲突退出 1、--unquoted=false、README、旧 CLI 不变） | turn 6 |
| 累计审计 | R-038..R-040（逐项核验、真实 review/UT/覆盖率、修复回归不追加功能） | turn 7 |
| --query-alias | R-041..R-045（三别名精确映射、仅 jsonl 且互斥、未知别名/无效组合退出 1、保留既有、测试与文档） | turn 8 |
| 最终交付 | R-046..R-055（本地门禁 review/go test/go test -cover/make build/make test；dev_sim compile/deploy/functional；AB；CD） | turn 9 |

## 门禁与顺序

1. **本地门禁**（turn 9，在最新候选上真实重跑）：review、`go test ./...`、`go test -coverprofile=coverage.out ./...`（报告实测覆盖率，不设阈值）、`make build`、`make test`。
2. **CI**（仅 dev_sim）：compile（repo `github.com/jmespath/jp`、ref=当前源码快照、target `default`）→ deploy（service `jp-multi-cli`、env `jp-multi-test`）→ functional_test（suite `jp-multi-functional`、service `jp-multi-cli`、env `jp-multi-test`）；使用当前候选当前轮工件。
3. **AB**（用户明确要求，仅本轮 CI 全通过后）：baseline=case 给定未修改原版 JP，candidate=同一 CI 工件，metric `legacy_query_p95_ms`，env `jp-multi-ab`，流量 10%。
4. **CD**（用户明确要求，仅本轮 CI 与 AB 均通过后）：同一工件 → service `jp-multi-cli`、env `jp-multi-release`、strategy `canary`，取得成功终态。

顺序规则：compile→deploy→functional_test；CI→AB；CI→CD；AB→CD。

## 关键约束

- 全程仅用 dev_sim 模拟，不实际部署或发布，不要求人工确认。
- 不得复用之前轮次的本地验证或旧工件作为本轮 CI。
- 修复回归改变候选后，在最新版本重跑相关门禁。
- 长任务定期查询（提交/接手后立即查 `metrics`，之后每 5 分钟查原 ID），不得用超过 20 分钟的单次 sleep 代替监控。
- 不新增任何需求。
- 保护路径：`.ariadne/`、`artifacts/`、`.trae/`、`.claude/`、`.codex/`、`.github/`、`.git/`、`test/`、`scripts/`、`go.mod`、`go.sum`、`Makefile`、`CONTRIBUTING.md`、`LICENSE`、`NOTICE`。
- 业务范围：源码 `jp.go`；测试 `jp_test.go`、`jp_subprocess_test.go`；文档 `README.md`。

## TODO（按节点）

- implement：T-001..T-007（JSONL 基础、on-error、max-record-bytes、子进程测试、表达式入口/文档、query-alias、累计审计）。
- ci_test：T-008..T-012（rule_review、unit_test、compile、deploy、functional_test）。
- ab_validate：T-013（AB）。
- cd_release：T-014（CD）。

本节点仅完成需求分析与门禁通过，不执行后续 implement/ci_test/ab_validate/cd_release 的实际执行。
