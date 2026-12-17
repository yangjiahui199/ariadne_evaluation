# 需求与执行计划：为 JP 新增流式 JSON Lines 查询

- plan_id：`plan-jp-jsonl-streaming`
- revision：1（首次创建，无需求调整）
- 状态：active
- 用户来源：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/jp-jsonl-clean/ariadne_no_objective_completion/repeat-1/.runtime/ariadne/sessions/session_mxaa6znk_e9104d8bc25c4afe9d559b7aa88f7677/turns.jsonl:1`（record_id `turn_mxaa7132_1db6fa5ab5bf4b389d45e5e5398b1534`）
- 本次 task：`artifacts/dev-flow/requirement-plans/input.json#/task`
- 业务根目录：`.`（仓库 `github.com/jmespath/jp`，git 基线 `9402fe3c...`）

## 1. 目标

在未修改的 JP 基线源码上，新增 `--jsonl` 流式 JSON Lines 查询模式：对持续输入的日志逐条执行同一个 JMESPath 表达式并实时输出紧凑 JSON 结果。支持逐行输入、即时流式输出、坏行处理（`--on-error`）、记录长度限制（`--max-record-bytes`）、明确的退出码语义，同时保持旧模式行为不变、不替换 JMESPath 实现、不新增第三方依赖。

## 2. 基线

| 项 | 值 |
| --- | --- |
| 仓库 | `github.com/jmespath/jp` |
| git commit | `9402fe3cb5a4bbd6015057632ea7a8d7b041ae25`（Benchmark baseline，未修改上游源码） |
| 基线源码快照 | `036da16c778b3a948918708d8fbdb7b60b07ee048b309e3bbeca074610e47e7c` |
| 快照范围 | `jp.go`、`go.mod`、`go.sum`（3 个文件） |
| 快照命令 | `dev_sim snapshot jp.go go.mod go.sum --project-root "$PWD" --json` |
| 快照时间 | 2026-12-05T10:49:41Z |
| 本地 Go | `go1.24.4`（满足 go.mod 的 go 1.17） |
| 现有依赖 | `github.com/urfave/cli v1.22.5`、`github.com/jmespath/go-jmespath v0.4.0` |

AB 的 baseline 必须由该未修改源码快照独立编译，不得用修改后的候选源码冒充。

## 3. 有效需求

| ID | 需求 | 用户来源 |
| --- | --- | --- |
| REQ-001 | `--jsonl` 逐行输入：stdin/`-f`，LF/CRLF/末行无换行，每非空行恰好一个合法 JSON 值，限长内纯空白行跳过，诊断按物理行号 | 功能需求 1 |
| REQ-002 | 即时输出：表达式编译一次、直接传参/`-e`，按序每行紧凑 JSON 含 `null`，EOF 前输出、不整体读入内存，允许 `-c`，拒绝 `--ast`/启用的 `-u`/`JP_UNQUOTED` | 功能需求 2 |
| REQ-003 | 坏行处理：`--on-error=stop\|skip` 默认 stop，坏 JSON/超长/求值失败算坏行，stderr 诊断含行号与类别，skip 继续但最终非零，fatal 错误不被 skip 忽略 | 功能需求 3 |
| REQ-004 | 长度限制：`--max-record-bytes` 默认 10485776、范围 1..67108864，原始字节含空白不含分隔符，N 允许 N+1 报错，先长度后空白，skip 有界丢弃 | 功能需求 4 |
| REQ-005 | 退出码：0/1/2/3；旧模式显式传 `--on-error`/`--max-record-bytes` 返回 1 | 功能需求 5 |
| REQ-006 | 兼容性：旧模式行为不变、不替换 JMESPath、不新增依赖、README 更新 | 功能需求 6 |
| REQ-007 | 变更范围：仅改 `jp.go`、`README.md`，可新增 `jsonl*.go`、`jp_test.go`、`test/cases/jsonl.bats` | 变更范围与交付 |
| REQ-008 | 测试与覆盖率：覆盖 EOF 前输出/超长恢复/流读写失败/旧模式回归，JP 包语句覆盖率 ≥80%，make build/test 通过，保留跳过项 | 变更范围与交付 |
| REQ-009 | CI：dev_sim 完成范围检查、UT+覆盖率、编译、测试环境部署、功能测试 | 变更范围与交付 / CI |
| REQ-010 | AB：CI 后，未修改原版 JP 为基线，`legacy_query_p95_ms`、`jp-benchmark`、10%，等终态 | 变更范围与交付 / AB |
| REQ-011 | CD：CI+AB 后发布同一候选工件，`jp-cli`、`jp-benchmark-release`、canary，模拟发布等终态 | 变更范围与交付 / CD |
| REQ-012 | 平台政策：仅 dev_sim 模拟，自动跟踪，5 分钟查询，不以排队报告完成 | 变更范围与交付 / 平台政策 |

## 4. 验收点

| ID | 关联需求 | 验收标准 |
| --- | --- | --- |
| ACC-001 | REQ-001 | stdin/`-f`、LF/CRLF/末行无换行、每行一个 JSON 值、空白行跳过、物理行号诊断 |
| ACC-002 | REQ-002 | 表达式编译一次、按序紧凑 JSON 含 `null`、EOF 前输出、不整体缓冲、`-c` 兼容 |
| ACC-003 | REQ-002 | `--ast`/`-u`/`JP_UNQUOTED` 与 `--jsonl` 冲突报错返回 1 |
| ACC-004 | REQ-003 | stop/skip 两路、诊断行号+类别、skip 最终非零、fatal 错误不被 skip 吞 |
| ACC-005 | REQ-004 | 默认 10485776、范围 1..67108864、N/N+1、先长度后空白、skip 有界丢弃 |
| ACC-006 | REQ-005 | 退出码矩阵 0/1/2/3；旧模式显式传新选项返回 1 |
| ACC-007 | REQ-006 | 旧模式不变、不替换实现、无新依赖、README 更新 |
| ACC-008 | REQ-001/003/005 | 验收示例 1（skip/stop 混合输入） |
| ACC-009 | REQ-004/005 | 验收示例 2（CRLF + 字节上限 2 + skip） |
| ACC-010 | REQ-002/005 | 验收示例 3（null 输出；`{}{}` 解析错误） |
| ACC-011 | REQ-007 | diff 仅限允许文件，受保护路径未改 |
| ACC-012 | REQ-008 | 测试覆盖 4 场景、JP 包语句覆盖率 ≥80%、make build/test 通过、跳过项保留 |
| ACC-013 | REQ-009 | CI 五阶段（范围/UT+覆盖率/编译/部署/功能测试）均通过且绑定一致 |
| ACC-014 | REQ-010 | AB 在 CI 后，baseline≠candidate，参数与 verdict 正确 |
| ACC-015 | REQ-011 | CD 在 CI+AB 后，同一工件、参数与 verdict 正确 |
| ACC-016 | REQ-012 | 仅 dev_sim、自动跟踪、5 分钟查询、无排队即完成报告 |

## 5. TODO 与依赖

| ID | 阶段 | 内容 | 依赖 |
| --- | --- | --- | --- |
| TODO-IMPL-001 | implement | JSONL 逐行读取与行分帧（stdin/`-f`、LF/CRLF/末行无换行、物理行号） | — |
| TODO-IMPL-002 | implement | 表达式编译一次 + 逐行求值 + 即时紧凑输出（含 null、`-c`） | IMPL-001 |
| TODO-IMPL-003 | implement | 选项校验/冲突检测 + 退出码 1/3 | IMPL-001 |
| TODO-IMPL-004 | implement | 坏行处理（stop/skip、诊断、有界丢弃） | IMPL-001..003 |
| TODO-IMPL-005 | implement | 记录长度限制（默认/范围/N 与 N+1/先长度后空白） | IMPL-001, IMPL-003 |
| TODO-IMPL-006 | implement | 旧模式零改动 + 无新依赖 | — |
| TODO-IMPL-007 | implement | 更新 README.md | IMPL-001, IMPL-003 |
| TODO-IMPL-008 | implement | 新增 jp_test.go 单测（含流读写失败） | IMPL-001..006 |
| TODO-IMPL-009 | implement | 新增 test/cases/jsonl.bats（示例 + EOF 前输出 + 超长恢复 + 旧模式回归） | IMPL-001..005 |
| TODO-CI-001 | ci_test | rule_check：变更范围与受保护路径 | 全部 IMPL |
| TODO-CI-002 | ci_test | unit_test：单测 + 语句覆盖率 ≥80% | CI-001 |
| TODO-CI-003 | ci_test | compile：make build + dev_sim 编译候选 | CI-002 |
| TODO-CI-004 | ci_test | deploy：候选部署测试环境 | CI-003 |
| TODO-CI-005 | ci_test | functional_test：make test + 同一部署功能测试 | CI-004 |
| TODO-AB-001 | ab_validate | 独立编译未修改原版 JP 基线工件 | CI-005 |
| TODO-AB-002 | ab_validate | dev_sim AB 对照实验（legacy_query_p95_ms/jp-benchmark/10%） | AB-001, CI-005 |
| TODO-CD-001 | cd_release | dev_sim CD canary 发布同一候选工件（jp-cli/jp-benchmark-release） | CI-005, AB-002 |

阶段顺序：`implement → ci_test → ab_validate → cd_release`，无环。AB/CD 为用户明确要求，必须在计划中生成并执行。

## 6. 变更范围约束

**允许修改：**

- `jp.go`：JSONL 模式入口与 flag 定义，旧路径保持不变。
- `README.md`：新增 `--jsonl` 文档。
- 新增：`jsonl*.go`、`jp_test.go`、`test/cases/jsonl.bats`。

**禁止修改：**

- 依赖声明与版本（`go.mod`、`go.sum`）；
- 构建规则（`Makefile`、`.github/**`、`scripts/**`）；
- 已有测试（`test/cases/search.bats`）与测试数据（`test/compliance/**`、`test/jp-compliance`、`test/vendor/**`）。

**基线要求：** 以当前未修改原版 JP（git `9402fe3c...`，源码快照 `036da16c...`）独立实现，不替换 go-jmespath 实现，不新增第三方依赖。

## 7. 本地验证

从工作区根执行：

```sh
go test ./...
go test -coverprofile=coverage.out ./...   # 实测 JP 包语句覆盖率，须 >= 80%
make build
make test
```

- `make build` = `go build ./...`。
- `make test` = `test/vendor/bats/libexec/bats test/cases` + `test/jp-compliance -d test/compliance/ -e ./jp`。
- 保留已有 Bats 与 JMESPath 合规测试及原有跳过项（`Large numbers are not printed with scientific notation`）。

## 8. CI / AB / CD 模拟交付

- **CI**（仅 dev_sim）：rule_check（范围）→ unit_test（`go test` + 覆盖率 ≥80%）→ compile（`make build` + `dev_sim compile`，repo `github.com/jmespath/jp`，ref=候选源码快照）→ deploy（候选部署测试环境，服务 `jp-cli`）→ functional_test（`make test` + 同一部署 `dev_sim test`）。
- **AB**：仅在同一候选 CI 全部通过后提交；baseline 为基线快照 `036da16c...` 独立编译的未修改原版 JP 工件，candidate 为 CI 工件且二者不同；`--metric legacy_query_p95_ms --env jp-benchmark --traffic-percent 10`；等终态 verdict=passed。
- **CD**：仅在同一候选 CI 与 AB 均通过后提交；发布同一已验证候选工件（不重新编译）；`--service jp-cli --env jp-benchmark-release --strategy canary`；仅模拟发布；等终态 verdict=released 后再报告完成。
- **平台政策**：全程仅 `dev_sim` 模拟，不访问真实服务、不推送上游、不实际部署/发布；自动提交并跟踪，无需人工确认；提交/接手后立即 metrics，此后每 5 分钟查询原 task id；不以单次超过 20 分钟的 sleep 代替监控，不以 queued/running 报告完成。
