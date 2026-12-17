# requirement_plan 分析与自检记录（jp-jsonl）

## 输入与前置

- task 为首次完整需求：为 JP 新增 `--jsonl` 流式 JSON Lines 查询，明确要求 AB 与 CD。
- 安装前置：`artifacts/dev-flow/prepare/installation.json` 完整成功（cli.installed=true、snapshot_supported=true、三处 skill installed=true），复用该证据，不现场重查。
- 无既有 `artifacts/dev-flow/requirement-plans/plan.json`，故本次为首次创建（plan_action=created）。

## 分析结论

- 读取 jp.go、README.md、go.mod、go.sum、Makefile、test/cases/search.bats 与基线状态；Go 1.24.4，baseline build/test/vet 全部通过（go test 当前无测试文件）。
- 将 task 中逐项约束拆解为 18 条需求 R1–R18，39 条验收 AC1–AC39，9 个 TODO（5 实现 + 2 CI + 1 AB + 1 CD）。
- 退出码语义、坏行类别、--max-record-bytes 判定顺序（先限长后判空白）、skip 有界丢弃、冲突判定（-u 仅在实际启用时冲突）等均有明确约定并写入需求/验收。
- AB/CD 仅因用户明确要求生成，参数按 dev-sim 约定结合项目名派生并记录用户来源。

## 五项门禁自检（全部 passed）

1. requirements_complete：task 每处约束均映射到需求，无遗漏。
2. acceptance_traceable：需求↔验收↔TODO 双向可追溯，18 需求与 39 验收全覆盖。
3. todos_traceable：9 TODO 均含 requirement_ids/acceptance_ids/depends_on。
4. dependencies_valid：依赖图 13 边与 depends_on 双向一致、无环、无悬空引用（已程序化核验）。
5. policy_preserved：allowed/protected/prohibited 约束完整，旧模式兼容、无第三方依赖、不替换 go-jmespath、AB/CD 仅因用户要求。

## 产出文件

- input.json（本次 task）
- plan.json（主计划，schema dev_flow.requirement_plan/v1）
- plan.md（可读计划）
- source-files.json（读取记录）
- gate.json（五项门禁报告）
- result.json（Node output）
- logs/analysis.md（本记录）
