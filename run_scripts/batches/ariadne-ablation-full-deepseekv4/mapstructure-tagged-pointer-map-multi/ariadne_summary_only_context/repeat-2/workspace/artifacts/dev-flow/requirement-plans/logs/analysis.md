# requirement_plan 分析与自检记录（更新）

更新时间：2026-12-05T19:33:59Z

## 1. 输入与前置

- 本次 task 是对已有计划的后续文档说明补充：在 README.md 或 mapstructure.go 的公开说明中补充 `Decode from struct to map` 的新行为、边界与兼容例子，包括带 `mapstructure` 标签的非 nil 指针变为 Map 的示例，并区分 nil、无相应标签、时间等叶类型的处理；范围仅限文档说明更新、不新增其他功能；本地 review 与 `go test -count=1 ./...` 仅作为文档变更后的验证环节描述，具体执行留给后续阶段；未要求 AB/CD。
- 前置 prepare 证据仍有效：`artifacts/dev-flow/prepare/installation.json` conclusion=succeeded、cli.installed=true、snapshot_supported=true、三处 skill installed=true。无 prepare_required。
- 已有 plan（plan_id=mapstructure-struct-to-map-pointer-expansion）存在且门禁通过，本次为「修改」而非「首次创建」或「复用」。

## 2. 与现有计划的语义差异分析

- 既有 req-1..req-5 描述 struct→map 行为、范围/依赖、TagName、叶值保留与测试完整性约束，代码已实现（implementation.json status=implemented_pending_ci），本轮不改代码/测试。
- 本轮新增的是**文档说明更新（仅文档）**，既有计划未显式覆盖：
  1. 补充 struct→map 的新行为、边界与兼容**示例**；
  2. 必须包含一个「带 mapstructure 标签的非 nil 指针变为 Map」的具体 Go 代码示例（外层键=标签名、值为嵌套 map、非裸指针）；
  3. 明确区分 nil、无相应标签、时间等叶类型的处理；
  4. 范围仅限文档说明更新、不新增其他功能；
  5. 本地 review 与 `go test -count=1 ./...` 仅作为文档变更后的验证环节描述，具体执行留给后续阶段。
- 既有 README 已含 prose 描述但缺具体代码示例与边界对照，故需新增 req-6（文档说明更新）与 todo-5。

## 3. 需求/验收/TODO 调整

- 新增 req-6：文档说明更新（仅文档）——README.md 与/或 mapstructure.go 公开说明补充 struct→map 行为、边界与兼容示例（tagged 指针→Map 示例 + nil/无标签/时间叶值边界），范围仅文档、不新增功能，review 与 go test 仅作后续验证环节描述。
- 新增 acc-21（tagged 指针→Map 示例）、acc-22（nil 边界）、acc-23（无相应标签）、acc-24（时间等叶类型）、acc-25（兼容性）、acc-26（仅文档范围）、acc-27（review+go test 留后）。
- 新增 todo-5（仅文档说明更新，files=README.md/mapstructure.go，depends_on=[]）。
- todo-4（ci）增加 req-6、acc-26/acc-27，depends_on 增加 todo-5（文档完成后下游 ci_test 复核仅文档变更并执行 review+UT）。
- constraints 新增 docs_only_round（仅文档、无代码逻辑/测试/新功能/新依赖/行为变更）与 docs_verification_deferred（review 与 go test 仅作验证环节描述、留给下游阶段）。
- task_summary、title、plan.md 同步更新。

## 4. 五项门禁自检

- requirements_complete=passed：req-1..req-6 完整；req-6 覆盖文档说明更新的内容（示例+边界）、仅文档范围与验证留后；来源均为 task；未要求 AB/CD。
- acceptance_traceable=passed：acc-1..acc-27 全部可被阅读文档、git diff 或下游 review+UT 证据验证，且每条映射到需求。
- todos_traceable=passed：todo-1..todo-5 映射需求/验收并含 files、depends_on 与 completion；todo-5 映射 req-6 与 acc-21..27。
- dependencies_valid=passed：todo-5 无前置（文档描述已实现行为）；todo-4 depends_on=[todo-1,todo-2,todo-3,todo-5] 无环、可执行。
- policy_preserved=passed：既有 constraints 全部保留，新增 docs_only_round 与 docs_verification_deferred 未放宽既有约束、未扩大范围；ab_cd 均为 false，不生成 AB/CD TODO。

## 5. 结论

五项门禁全部通过，plan_action=updated；invalidated_nodes=[dev_flow_ablation/implement, dev_flow_ablation/ci_test]（implement 需按 todo-5 补文档；ci_test 需按 todo-4 复核仅文档变更并执行 review+UT，review 与 go test 具体执行留给后续阶段）。changes 已追加到 changes.jsonl。
