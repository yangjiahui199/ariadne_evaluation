# requirement_plan 分析与自检记录（0005）

- 生成时间：2026-12-05T11:47:34Z
- 结论：修订原计划（plan_action=updated）

## 1. 输入分析

- 本次 task：将最新需求固化为有效需求计划与实现 TODO——针对已存在的包级公开函数 `Compare(a, b UUID) int`，在 `util.go` 的公开 GoDoc 或 `README.md` 中补充新行为、边界与兼容例子，并明确说明对整个 16 字节 UUID 按无符号字典序比较、返回 -1/0/+1、不是时间顺序（非版本位/时间排序）。约束：只更新相关说明、不新增其他功能；改动范围仅限 `util.go` 公开 GoDoc 或 `README.md` 的说明内容；不改 UUID 的表示/生成/解析逻辑，保持依赖及不相关行为不变。执行约束：完成说明更新后做本地 review 并执行 `go test -count=1 ./...`、保存命令/退出码/结果；仅执行 review 与 UT，禁模拟编译/部署/功能测试/AB/CD，全程无需人工确认。本节点只完成需求计划更新与验收标准/实现 TODO 固化，不实施文档修改、不执行 `go test`；实现与 CI 验证留待后续阶段。
- 现有产物：`artifacts/dev-flow/requirement-plans/` 已存在 plan.json/plan.md/gate.json/result.json/input.json/source-files.json/changes.jsonl → 在原计划上修改。

## 2. 前置核验

- `artifacts/dev-flow/prepare/installation.json`：conclusion=succeeded，CLI installed=true、snapshot_supported=true，三处 skill installed=true → prepare 前置通过，复用该证据，不返回 prepare_required。

## 3. 代码现状（只读）

- `util.go`：已存在 `Compare(a, b UUID) int`（`bytes.Compare(a[:], b[:])`），公开 GoDoc 已说明逐字节字典序、0/-1/+1、首个不同字节决定结果、不依赖文本/版本/变体/时间戳排序，并已含 `sort.Slice` 排序比较器用法示例；为文档更新落点之一。
- `README.md`：已有 `Compare` 章节（`Compare(a, b UUID) int` 逐字节字典序、0/-1/+1），为文档更新落点之一（与 util.go GoDoc 二者至少其一）。
- `util_test.go`：已存在 Compare 相关单元测试；本轮只读，不修改、不运行测试。

## 4. 需求与计划产物修改

- 保留稳定 ID：REQ-1、REQ-2、REQ-4、REQ-5、REQ-6、AC-1..AC-17、CON-1..CON-10、IMPL-1、IMPL-3、CI-2、DEP-1..2。
- 修改：REQ-3 标题与描述改为「更新 Compare 的公开文档说明」，明确在 util.go 公开 GoDoc 或 README.md 中补充新行为、边界与兼容例子，明确无符号 16 字节字典序、-1/0/+1、非时间顺序；IMPL-2 标题/描述/验收引用更新（新增 AC-18 与 CON-11）；CI-1 描述/验收引用更新（新增 AC-18 与 CON-11，核对文档语义）。
- 新增：AC-18（文档明确说明无符号字典序、16 字节、-1/0/+1、非时间顺序并含兼容例子）；CON-11（文档说明改动仅限 util.go 公开 GoDoc 或 README.md 说明内容，不新增其他功能）。
- 未生成 AB/CD TODO；未把 compile/deploy/functional_test/AB/CD 写入需求。

## 5. 五项门禁自检

- requirements_complete：passed（REQ-1..REQ-6 与 CON-1..CON-11 完整；文档说明需求固化为 REQ-3，文档范围固化为 CON-11）。
- acceptance_traceable：passed（AC-1..AC-18 全部映射需求/约束；AC-18→REQ-3 与 CON-11）。
- todos_traceable：passed（IMPL-2 已纳入 AC-18 与 CON-11，CI-1 纳入 AC-18 与 CON-11，无悬空/循环引用）。
- dependencies_valid：passed（prepare 前置复用证据，无第三方依赖，TODO 顺序无循环）。
- policy_preserved：passed（约束保留未放宽，未生成 AB/CD TODO，未改表示/生成/解析；新增 AC-18/CON-11 仅细化文档说明需求与文档范围）。

## 6. 发布

- 写入 gate.json、result.json、changes.jsonl、input.json、source-files.json、plan.json、plan.md；plan_action=updated；changes_ref=artifacts/dev-flow/requirement-plans/changes.jsonl。
- invalidated_nodes：dev_flow_ablation/implement、dev_flow_ablation/ci_test（文档说明需求细化，旧实现/CI 证据需按新 AC-18 与 CON-11 重验）。
