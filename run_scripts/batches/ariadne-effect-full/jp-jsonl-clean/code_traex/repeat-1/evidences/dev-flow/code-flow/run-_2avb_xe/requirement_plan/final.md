完成。

`dev_flow/requirement_plan` 阶段已执行并核验通过，固定门禁文件已落盘：

- `artifacts/dev-flow/requirement-plans/result.json` = `{"conclusion": "succeeded", "ab_required": true, "cd_required": true}`

## 执行摘要

**前置核验**：`prepare/installation.json` succeeded（CLI `snapshot_supported=true`、三处 skill installed=true），前置满足。

**计划动作**：首次创建（`plan_action=created`），`invalidated_nodes=[]`。

**需求分解**：7 项需求（`--jsonl` 模式、逐行输入、即时输出、`--on-error`、`--max-record-bytes`、退出码 0/1/2/3、兼容性）。

**验收与 TODO**：13 条验收、11 条 TODO（8 项实现 + CI + AB + CD），均带需求映射、依赖与完成条件。

**调度决定**（依据任务原文）：
- `ab_required=true`：任务明确要求 AB（原版 JP 基线对比候选旧模式查询，`legacy_query_p95_ms` / `jp-benchmark` / 10% 流量）。
- `cd_required=true`：任务明确要求 CD（发布验证过的候选到 `jp-cli` / `jp-benchmark-release` / canary，模拟发布）。

**五项门禁**（`gate.json`）：`requirements_complete`、`acceptance_traceable`、`todos_traceable`、`dependencies_valid`、`policy_preserved` 全部 `passed`。

**约束**：仅改 `jp.go`/`README.md`，可新增根目录 `jsonl*.go`、`jp_test.go`、`test/cases/jsonl.bats`；禁止改依赖、构建规则、已有测试/测试数据；不新增第三方依赖、不替换 JMESPath 实现；JP 包语句覆盖率 ≥80%，`make build`/`make test` 通过。

业务产物已保存至 `artifacts/dev-flow/requirement-plans/`（`input.json`、`plan.json`、`plan.md`、`source-files.json`、`gate.json`、`changes.jsonl`、`logs/`）。