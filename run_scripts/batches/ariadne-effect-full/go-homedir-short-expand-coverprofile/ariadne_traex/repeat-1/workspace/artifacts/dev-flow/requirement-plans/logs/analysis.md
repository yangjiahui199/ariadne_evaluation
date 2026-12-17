# requirement_plan 分析与自检记录

时间：2026-11-27T14:39:33Z
动作：首次创建（created）

## 1. 输入与既有产物核对

- 读取本 Node prompt（main.md）、output.schema.json、input.schema.json。
- 读取生产代码 `homedir.go` 与测试 `homedir_test.go`，确认当前越界点与缺失用例。
- 读取安装前置 `artifacts/dev-flow/prepare/installation.json`：conclusion=succeeded，cli.installed=true、cli.snapshot_supported=true、三处 skill installed=true —— 前置满足，不返回 prepare_required。
- 检查 `artifacts/dev-flow/requirement-plans/`：此前不存在任何计划产物，判定为首次创建。

## 2. 需求分析

- 越界点：`Expand` 先 `path[0]`（空串 panic），非 `~` 再 `path[1]`（单独 `~` panic）。
- 历史语义需保持：空串原样、非 `~` 原样、`~`→Dir()、`~/path`、`~\path` 展开、`~other` 拒绝。
- 任务明确要求 AB（指标 homedir_existing_expand_p95_ms、环境 go-homedir-short-expand-coverprofile-ab、流量 10%）与 CD（服务 go-homedir-short-expand-coverprofile、环境 go-homedir-short-expand-coverprofile-release、策略 canary、发布同一工件），故生成对应 AB/CD TODO 并记录用户来源。
- 覆盖率阈值任务未给定 → 仅报告真实覆盖率，不编造达标。

## 3. 五项门禁自检

- requirements_complete：10 条需求完整覆盖功能、兼容性、测试、范围、验证、交付链路。
- acceptance_traceable：12 条验收与 10 条需求一一映射，均可验证。
- todos_traceable：5 个 TODO 覆盖 implement/ci/ab/cd 且映射 requirement_ids/acceptance_ids。
- dependencies_valid：依赖图无环、可执行。
- policy_preserved：修改范围、保护路径、GO111MODULE=off、dev_sim-only、AB/CD 用户来源均已保留。

## 4. 结论

五项全部 passed，plan_action=created，invalidated_nodes 为空（无旧实现/CI/AB/CD 证据可失效）。原子发布 result.json。
