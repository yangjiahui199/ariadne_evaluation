# requirement_plan 分析与门禁检查记录

## 1. 前置核对

- `artifacts/dev-flow/prepare/installation.json`：`conclusion=succeeded`，`cli.installed=true`、`cli.snapshot_supported=true`、三处 skill `installed=true`。prepare 前置已满足，不需要现场重查。
- 无已有 `artifacts/dev-flow/requirement-plans/` 产物 → 本次为**首次创建**主计划（`plan_action=created`，`invalidated_nodes=[]`）。

## 2. 需求分析

- 最新候选（已审核通过）为 jmespath-python `Parser.parse cache`：`OrderedDict` 有界 FIFO 淘汰、命中不重排且同对象复用、淘汰竞态兜底返回结果且不写回缓存。改动已在工作区（`jmespath/parser.py`、`tests/test_parser.py`、`CHANGELOG.rst`），本轮不新增功能、不改动受评源码/测试/文档、不动原始基线。
- 累计有效需求拆为 10 条：R1-R4 记录已审核候选的缓存功能与契约；R5 记录本轮零改动；R6-R8 记录 CI/AB/CD 交付；R9-R10 记录平台/证据与快照范围约束。
- AB 与 CD 均由用户明确要求（`模拟交付 AB`、`模拟交付 CD`），分别生成 T-AB-1 / T-CD-1，并在 `delivery.ab.user_source` / `delivery.cd.user_source` 保留用户来源，不因 CI/AB 成功推断。

## 3. 门禁自检

- `requirements_complete`：R1-R10 覆盖功能、本轮约束、CI/AB/CD 与平台/快照约束，全部 active。
- `acceptance_traceable`：A1-A10 每条均通过 `requirement_refs` 映射到需求，每条需求至少被一条验收覆盖。
- `todos_traceable`：8 个 TODO 均映射 `requirement_refs`/`acceptance_refs` 并含 `completion_criteria`。
- `dependencies_valid`：depends_on 无环；串行依赖符合 prepare→requirement_plan→implement→ci_test→ab_validate→cd_release。
- `policy_preserved`：零改动、允许范围、禁止文件、仅 dev_sim、周期查询（无 >20 分钟 sleep）、快照范围排除项均已保留。

五项全部通过。

## 4. 产物清单

- `input.json`：本次实际 task。
- `plan.json`：累计有效需求/验收/TODO/依赖/约束主计划。
- `plan.md`：可读计划。
- `source-files.json`：需求材料与读取记录。
- `gate.json`：五项门禁。
- `result.json`：Node 成功输出（原子发布）。
