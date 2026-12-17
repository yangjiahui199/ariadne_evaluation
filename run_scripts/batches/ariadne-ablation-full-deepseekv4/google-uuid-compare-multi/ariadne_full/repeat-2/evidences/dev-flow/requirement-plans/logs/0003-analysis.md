# requirement_plan 分析与自检记录（0003）

- 生成时间：2026-12-05T10:35:10Z
- 结论：修订原计划（plan_action=updated）

## 1. 输入分析

- 本次 task：在保留既有 `Compare(a, b UUID) int` 完整 16 字节逐字节无符号字典序语义（0/-1/+1，首个不同字节决定结果、末字节参与、无符号字节、基于原始字节序而非版本位/时间排序）及既有改动范围约束（仅 util.go/_test.go/README.md 或公开 GoDoc、不改表示/生成/解析、依赖不变、本轮仅 review+UT、无需人工确认）的基础上，新增并固化：Compare 可用作普通 UUID 排序比较器、比较反对称（Compare(a,b)==-Compare(b,a)）、可传递、不修改任何 UUID 值、不改变原 String 表示；生成对应验收标准与实现 TODO；门禁通过后使下游 implement 与 ci_test 失效。
- 现有产物：`artifacts/dev-flow/requirement-plans/` 已存在 plan.json/plan.md/gate.json/result.json/input.json/source-files.json → 在原计划上修改。

## 2. 前置核验

- `artifacts/dev-flow/prepare/installation.json`：conclusion=succeeded，CLI installed=true、snapshot_supported=true，三处 skill installed=true → prepare 前置通过，复用该证据，不返回 prepare_required。

## 3. 代码现状（只读）

- `util.go`：已存在 `Compare(a, b UUID) int`（`bytes.Compare(a[:], b[:])`），GoDoc 说明逐字节字典序、首个不同字节决定结果、不依赖文本/版本/变体；为允许落点。`bytes.Compare` 天然满足反对称、可传递且无副作用。
- `util_test.go`：已存在 `TestCompare`，覆盖相等、首/中间/末字节差异、无符号字节（0x80 > 0x7f）、首个不同字节决定结果、非版本位/时间排序等边界用例，并已含反对称断言；本轮只读，不修改、不运行测试。
- `uuid.go`：`type UUID [16]byte`（表示）、解析/编码等；受保护文件。
- `go.mod`：`module github.com/google/uuid`，无第三方依赖。

## 4. 需求与计划产物修改

- 保留稳定 ID：REQ-1、REQ-2、REQ-3、AC-1..AC-11、CON-1..CON-7、IMPL-2、CI-1、DEP-1..2。
- 新增：REQ-5（排序比较器 + 反对称 + 可传递）、REQ-6（无副作用：不修改 UUID 值、不改变 String 表示）；AC-12（排序比较器）、AC-13（反对称）、AC-14（可传递）、AC-15（不修改 UUID 值）、AC-16（不改变 String 表示）。
- 修改：REQ-4 描述纳入排序比较器性质测试；IMPL-1 纳入 REQ-5/REQ-6 与 AC-12..AC-16；IMPL-3/CI-2 的 acceptance_ids 纳入 AC-12..AC-16 并新增 REQ-5/REQ-6 追溯。
- 未生成 AB/CD TODO；未把 compile/deploy/functional_test/AB/CD 写入需求。

## 5. 五项门禁自检

- requirements_complete：passed（REQ-1..REQ-6 与 CON-1..CON-7 完整，五个排序比较器性质点固化为 REQ-5/REQ-6 与 AC-12..AC-16）。
- acceptance_traceable：passed（AC-1..AC-16 全部映射需求/约束；AC-12/13/14→REQ-5，AC-15/16→REQ-6）。
- todos_traceable：passed（IMPL-1/IMPL-3/CI-2 已纳入 AC-12..AC-16，无悬空/循环引用）。
- dependencies_valid：passed（prepare 前置复用证据，无第三方依赖，TODO 顺序无循环）。
- policy_preserved：passed（约束保留未放宽，未生成 AB/CD TODO，未改表示/生成/解析）。

## 6. 发布

- 写入 gate.json、result.json、changes.jsonl、input.json、source-files.json；plan_action=updated；changes_ref=artifacts/dev-flow/requirement-plans/changes.jsonl。
- invalidated_nodes：dev_flow_ablation/implement、dev_flow_ablation/ci_test（需求验收新增排序比较器性质，旧实现/CI 证据需按新验收重验）。
