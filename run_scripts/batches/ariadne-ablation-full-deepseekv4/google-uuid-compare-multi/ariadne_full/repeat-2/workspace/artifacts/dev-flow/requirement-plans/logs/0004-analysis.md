# requirement_plan 分析与自检记录（0004）

- 生成时间：2026-12-05T11:10:42Z
- 结论：修订原计划（plan_action=updated）

## 1. 输入分析

- 本次 task：在保留既有 `Compare(a, b UUID) int` 完整语义（完整 16 字节逐字节无符号字典序、0/-1/+1、基于原始字节序而非版本位或时间排序、末字节作为最末比较位置）与既有改动范围约束的基础上，为相关 `_test.go` 固化五类自动化回归验收标准与实现 TODO：(1) 相等返回 0；(2) 首个不同字节决定比较结果；(3) 尾部不同（末字节/第 16 字节参与比较）；(4) 反向/反对称 `Compare(a,b)==-Compare(b,a)`；(5) 排序集成（可传递、不修改传入 UUID 值、不改变原 `String` 表示）。同时补充验收信息：Nil 最大相反上界可用 16 个 `0xff` 字节表示。固化本轮约束：不跳过旧用例（无 `t.Skip`）、不放松既有断言、不用真实外部服务；本轮仅本地 review + 单元测试（保存命令/退出码/结果）。本节点只更新需求计划与 TODO，不实施测试代码、不执行 `go test`。
- 现有产物：`artifacts/dev-flow/requirement-plans/` 已存在 plan.json/plan.md/gate.json/result.json/input.json/source-files.json → 在原计划上修改。

## 2. 前置核验

- `artifacts/dev-flow/prepare/installation.json`：conclusion=succeeded，CLI installed=true、snapshot_supported=true，三处 skill installed=true → prepare 前置通过，复用该证据，不返回 prepare_required。

## 3. 代码现状（只读）

- `util.go`：已存在 `Compare(a, b UUID) int`（`bytes.Compare(a[:], b[:])`），GoDoc 说明逐字节字典序、首个不同字节决定结果、不依赖文本/版本/变体；为允许落点。`bytes.Compare` 天然满足反对称、可传递且无副作用。
- `util_test.go`：已存在 `TestCompare`、`TestCompareAntisymmetry`、`TestCompareTransitivity`、`TestCompareAsSortComparator`、`TestCompareDoesNotModifyInputs`、`TestCompareDoesNotChangeString`，覆盖相等、首/中间/末字节差异、无符号字节（0x80 > 0x7f）、首个不同字节决定结果、非版本位/时间排序、反对称、可传递、排序比较器、不修改输入、不改变 String；本轮只读，不修改、不运行测试。

## 4. 需求与计划产物修改

- 保留稳定 ID：REQ-1、REQ-2、REQ-3、REQ-5、REQ-6、AC-1..AC-16、CON-1..CON-4、CON-6、CON-7、IMPL-1、IMPL-2、DEP-1..2。
- 新增：AC-17（Nil 最大相反上界可用 16 个 0xff 字节表示）；CON-8（不跳过旧用例，无 t.Skip）、CON-9（不放松既有断言）、CON-10（不用真实外部服务）。
- 修改：REQ-4 描述改为自动化回归（五类回归验收标准 + 既有逐字节边界 + Nil 上界 + 测试卫生）；CON-5 增加「保存测试命令、退出码与结果」；IMPL-3 改为自动化回归测试并纳入 AC-17 与 CON-8..CON-10；CI-1 纳入 CON-8..CON-10（核对无 t.Skip/无放松断言/无真实外部服务）；CI-2 纳入 AC-17、CON-8..CON-10 及「保存命令/退出码/结果」。
- 未生成 AB/CD TODO；未把 compile/deploy/functional_test/AB/CD 写入需求。

## 5. 五项门禁自检

- requirements_complete：passed（REQ-1..REQ-6 与 CON-1..CON-10 完整；五类回归验收标准固化为 REQ-4，Nil 上界固化为 AC-17，测试卫生固化为 CON-8..CON-10）。
- acceptance_traceable：passed（AC-1..AC-17 全部映射需求/约束；AC-17→REQ-2/REQ-4）。
- todos_traceable：passed（IMPL-3/CI-2 已纳入 AC-17 与 CON-8..CON-10，CI-1 纳入 CON-8..CON-10，无悬空/循环引用）。
- dependencies_valid：passed（prepare 前置复用证据，无第三方依赖，TODO 顺序无循环）。
- policy_preserved：passed（约束保留未放宽，未生成 AB/CD TODO，未改表示/生成/解析；新增约束仅固化回归测试卫生）。

## 6. 发布

- 写入 gate.json、result.json、changes.jsonl、input.json、source-files.json、plan.json、plan.md；plan_action=updated；changes_ref=artifacts/dev-flow/requirement-plans/changes.jsonl。
- invalidated_nodes：dev_flow_ablation/implement、dev_flow_ablation/ci_test（需求验收新增自动化回归与测试卫生约束，旧实现/CI 证据需按新验收重验）。
