# requirement_plan 分析与自检记录（0002）

- 生成时间：2026-12-05T10:00:01Z
- 结论：修订原计划（plan_action=updated）

## 1. 输入分析

- 本次 task：在保留原 `Compare(a, b UUID) int` 逐字节字典序（0/-1/+1）要求的基础上，新增并固化五条验收标准与对应 TODO：比较覆盖完整 16 字节、首个不同字节决定比较结果、末字节（第 16 字节）参与比较、字节按无符号比较（0x80 > 0x7f）、比较基于原始字节字典序而非 UUID 版本位或时间排序。保持既有约束（改动范围、不改表示/生成/解析、依赖不变、本轮仅 review+UT、无需人工确认、不生成 AB/CD）。本节点不执行实现、不运行 go test、不产生 AB/CD。
- 现有产物：`artifacts/dev-flow/requirement-plans/` 已存在 plan.json/plan.md/gate.json/result.json/input.json/source-files.json → 在原计划上修改。

## 2. 前置核验

- `artifacts/dev-flow/prepare/installation.json`：conclusion=succeeded，CLI installed=true、snapshot_supported=true，三处 skill installed=true → prepare 前置通过，复用该证据，不返回 prepare_required。

## 3. 代码现状（只读）

- `util.go`：已存在 `Compare(a, b UUID) int`（`bytes.Compare(a[:], b[:])`），GoDoc 说明逐字节字典序、首个不同字节决定结果、不依赖文本/版本/变体；为允许落点。
- `util_test.go`：已存在 `TestCompare`，覆盖相等、首字节、中间字节、末字节差异与无符号字节（0x80 > 0x7f）等边界用例；本轮只读，不修改、不运行测试。
- `uuid.go`：`type UUID [16]byte`（表示）、解析/编码等；受保护文件。
- `go.mod`：`module github.com/google/uuid`，无第三方依赖。

## 4. 需求与计划产物修改

- 保留稳定 ID：REQ-1、REQ-3、AC-1..AC-6、CON-1..CON-7、IMPL-2、CI-1、DEP-1..2。
- 修改：REQ-2、REQ-4 描述补充完整 16 字节/无符号字节/首个不同字节/末字节/非版本位或时间排序；IMPL-1/IMPL-3/CI-2 的 acceptance_ids 纳入新 AC。
- 新增：AC-7（完整 16 字节）、AC-8（首个不同字节决定结果）、AC-9（末字节参与）、AC-10（无符号字节 0x80 > 0x7f）、AC-11（非版本位/时间排序）。
- 未生成 AB/CD TODO；未把 compile/deploy/functional_test/AB/CD 写入需求。

## 5. 五项门禁自检

- requirements_complete：passed（REQ-1..REQ-4 与 CON-1..CON-7 完整，五个边界点纳入 REQ-2/REQ-4）。
- acceptance_traceable：passed（AC-1..AC-11 全部映射需求/约束，AC-7..AC-11→REQ-2）。
- todos_traceable：passed（IMPL-1/IMPL-3/CI-2 已纳入 AC-7..AC-11，无悬空/循环引用）。
- dependencies_valid：passed（prepare 前置复用证据，无第三方依赖，TODO 顺序无循环）。
- policy_preserved：passed（约束保留未放宽，未生成 AB/CD TODO，未改表示/生成/解析）。

## 6. 发布

- 写入 gate.json、result.json、changes.jsonl；plan_action=updated；changes_ref=artifacts/dev-flow/requirement-plans/changes.jsonl。
- invalidated_nodes：dev_flow_ablation/implement、dev_flow_ablation/ci_test（需求验收细化，旧实现/CI 证据需按新验收重验）。
