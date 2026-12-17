# requirement_plan 分析与自检记录

## 输入与前置

- 本轮 task（追加）：保留叶值、nil 与反向解码 —— 不得解引用并展开时间、标量指针和没有对应标签的叶结构；nil 指针不 panic；原有 map→struct 行为不变。允许范围仅 `mapstructure.go` struct→map 路径、`mapstructure_test.go`、`README.md`；不得引入依赖或改变反向解码规则；完成后本地 review + `go test -count=1 ./...` 并保存命令/退出码/结果；仅 review+UT，不做 AB/CD。
- 未提供 task_ref/prepared_ref/checkpoint_ref。
- 前置 prepare：`artifacts/dev-flow/prepare/installation.json` conclusion=succeeded，cli.installed=true、cli.snapshot_supported=true，三处 skill installed=true。满足主线前置，无需 prepare_required。

## 计划判定

- 已有 plan.json/plan.md（上一轮依据 squash/自定义 TagName 需求细化过）。本轮 task 相比上一轮新增三类需求/约束：保留叶值（时间/标量指针/无标签叶结构不得解引用展开）、nil 指针不 panic、反向 map→struct 解码规则不变。属于需求调整 → 选择「修改」，plan_action=updated。
- 受影响项：REQ-1（明确 structHasTag 门控：仅指向含标签结构体才展开）、REQ-2（补充时间值/无标签叶结构保持原样、nil 不 panic）、REQ-4/REQ-5（扩展测试与 README 范围）；新增 REQ-9/REQ-10/REQ-11/ACC-9/ACC-10/ACC-11/TODO-9/TODO-10/TODO-11。上一轮已完成 TODO-1/TODO-2/TODO-3 保持 completed，TODO-4/TODO-5 依赖扩展后仍 pending 待重验。未受影响项（REQ-3、REQ-6 主体、REQ-7/REQ-8、约束基础、稳定 ID、历史记录）保留。
- invalidated_nodes=["implement"]：REQ-9/REQ-10/REQ-11 新增后，实现需补叶值/nil 测试、修复 squash nil 判空并重跑完整测试与反向解码回归。

## 需求分析

- 定位 `mapstructure.go` 的 `decodeMapFromStruct`（910-1021 行）：
  - `structHasTag(t, tagName)`（889-908 行）只统计导出字段的非空配置标签；`time.Time` 字段全部未导出 → 返回 false；无标签叶结构体（如 `Basic` 无标签字段）→ 返回 false。因此这两类都不会被展开为嵌套 map，符合 REQ-9 的保留叶值要求。
  - 新增解引用逻辑（970-973 行）为 `v.Kind()==Ptr && !v.IsNil() && v.Elem().Kind()==Struct && structHasTag(...)`：已判空（nil 不 panic）、已排除标量指针（Elem 非 Struct 不展开）、已排除无标签叶结构（structHasTag false）。标量指针走 default 分支保留原指针。
  - squash 分支（944-955 行）第 947 行 `if v.Kind() == reflect.Ptr && v.Elem().Kind() == reflect.Struct { v = v.Elem() }` 未判空：被 `,squash` 展平的 nil 嵌入指针会在此 `v.Elem()` panic。这是 REQ-10 需要修复的具体位置（解引用前补 `!v.IsNil()`）。
  - 标签读取统一使用 `d.config.TagName`（927、971 行），`NewDecoder` 仅在 TagName 为空时回退默认 `"mapstructure"`（380-381 行），无写死默认标签（REQ-8 已满足）。
- 反向解码：本轮改动仅限 `decodeMapFromStruct`（struct→map 路径），不触及 `decodeStructFromMap`/`decodePtr` 等反向路径；`map→struct` 行为不变（REQ-11）。
- 本地核验：`go test -count=1 ./...` 当前通过（exit 0，ok github.com/mitchellh/mapstructure）。当前测试缺少「保留叶值（*time.Time/标量指针/无标签叶结构）」与「squash nil 嵌入指针不 panic」两类用例，需在实现阶段补上。
- 结论：功能层面当前解引用逻辑已满足保留叶值与 nil 判空（除 squash 分支 947 行 nil panic 需修复）；本轮实现阶段主要为修复 squash nil 判空、补叶值/nil 测试、扩展 README 并核验反向解码无回归，不做 AB/CD。

## 调度决定

- AB 实验：任务明确「不执行 AB」→ ab_required=false。
- CD 发布：任务明确「不执行 CD」→ cd_required=false。

## 五项门禁

全部通过（详见 gate.json）：requirements_complete、acceptance_traceable、todos_traceable、dependencies_valid、policy_preserved 均为 passed。

---

## 2026-11-27T21:06:51Z 本轮：补充验收信息

### 输入与前置

- 本轮 task（补充验收信息）：同一结构可包含 `,squash` 的容器、带自定义标签的内部配置对象，以及不应该递归展平的时间和标量指针。这条只提供后续验收信息，不需要修改代码或执行平台任务；确认收到后结束本轮。
- 未提供 task_ref/prepared_ref/checkpoint_ref。
- 前置 prepare 仍完整成功（installation.json conclusion=succeeded，cli.snapshot_supported=true）。

### 计划判定

- 已有 plan.json/plan.md 满足既有需求；本轮为「补充验收信息」——澄清同一结构体可组合三种元素（squash 容器 / 自定义标签内部配置对象 / 不展平的时间与标量指针）。属于验收范围补充 → 选择「修改」，plan_action=updated。
- 映射到既有需求：squash 容器 → REQ-7；自定义标签内部配置对象 → REQ-1/REQ-8；时间与标量指针不递归展平 → REQ-9。
- 改动：扩展 REQ-4 detail 覆盖「同一结构体组合 squash 容器 + 自定义标签内部配置对象 + 时间/标量指针」的场景；新增 ACC-12（requirement_id=REQ-4）。未新增实现 TODO（本轮仅补充验收信息，组合测试由既有测试 TODO-2/TODO-6/TODO-7/TODO-9 承接）。未受影响项（REQ-1/REQ-2/REQ-3/REQ-5/REQ-6/REQ-7/REQ-8/REQ-9/REQ-10/REQ-11、既有 TODO、约束、稳定 ID、历史记录）保留。
- invalidated_nodes=["implement"]：既有实现待重验状态不变。

### 调度决定

- AB 实验：任务未要求且明确「不需要执行平台任务」→ ab_required=false。
- CD 发布：任务未要求且明确「不需要执行平台任务」→ cd_required=false。

### 五项门禁

全部通过（详见 gate.json）：requirements_complete、acceptance_traceable、todos_traceable、dependencies_valid、policy_preserved 均为 passed。

---

## 2026-11-27T21:23:15Z 本轮：新增自动化回归

### 输入与前置

- 本轮 task：为 `Decode from struct to map` 补上可由 `go test -count=1 ./...` 实际发现并运行的自动化回归；覆盖嵌套标签、squash、显式 TagName 和 nil/时间叶值；不用跳过旧用例、放松断言或用真实外部服务。完成后本地 review + `go test -count=1 ./...`，保存命令/退出码/结果；仅 review+UT，不做模拟编译/部署/功能测试/AB/CD，无需人工确认。
- 未提供 task_ref/prepared_ref/checkpoint_ref。
- 前置 prepare 仍完整成功（installation.json conclusion=succeeded，cli.installed=true、cli.snapshot_supported=true，三处 skill installed=true）。满足主线前置，无需 prepare_required。

### 计划判定

- 已有 plan.json/plan.md（累计 REQ-1~REQ-11）。本轮 task 相比既有需求新增两点：把「补充单元测试」正式化为「可由 `go test -count=1 ./...` 发现并运行的自动化回归」，并新增三条明确约束——不得跳过旧用例、不得放松既有断言、不得使用真实外部服务。属于需求/约束调整 → 选择「修改」，plan_action=updated。
- 改动：新增 REQ-12（struct→map 自动化回归可发现可运行 + 覆盖四类场景 + 三条约束）、ACC-13（requirement_id=REQ-12）、TODO-12（requirement_id=REQ-12，新增并核验回归测试）；约束新增 regression_discoverable=true、no_skip_relax_external=true；TODO-4/TODO-5 依赖扩展加入 TODO-12，TODO-12 依赖 TODO-1。未受影响项（REQ-1~REQ-11、ACC-1~ACC-12、TODO-1~TODO-11 既有状态、约束基础、稳定 ID、历史记录）保留。
- invalidated_nodes=["implement"]：新增 REQ-12 后，实现阶段需核验回归用例可被 `go test -count=1 ./...` 发现运行，且无 t.Skip/放松断言/真实外部服务。

### 需求分析（佐证）

- 本地核验（只读，不改代码）：`go test -count=1 ./...` 退出码 0（ok github.com/mitchellh/mapstructure）。`go test -list` 可见回归用例 TestDecode_TaggedPointer_FromStructToMap / TestDecode_TaggedPointerDeep_FromStructToMap / TestDecode_TaggedPointerNil_FromStructToMap / TestDecode_TaggedPointerSquash_FromStructToMap / TestDecode_TaggedPointerCustomTagName_FromStructToMap / TestDecode_LeafValues_FromStructToMap / TestDecode_NilEmbeddedPointerSquash_FromStructToMap，均为 TestXxx 形式、无构建标签、无 t.Skip，覆盖嵌套标签（单层/多层）、squash 展平容器内带标签指针、显式 TagName、nil/时间叶值，且不使用真实外部服务/网络。
- 结论：本轮需求（自动化回归 + 不跳过/不放松/无外部服务约束）已由既有实现覆盖；计划仅追加 REQ-12/ACC-13/TODO-12 及两条约束，交 implement 阶段按 REQ-12 复核并重跑 `go test -count=1 ./...`，不做 AB/CD。

### 调度决定

- AB 实验：任务明确「不执行 AB」→ ab_required=false。
- CD 发布：任务明确「不执行 CD」→ cd_required=false。

### 五项门禁

全部通过（详见 gate.json）：requirements_complete、acceptance_traceable、todos_traceable、dependencies_valid、policy_preserved 均为 passed。

---

## 2026-11-27T21:38:28Z 本轮：更新用户可见的说明

### 输入与前置

- 本轮 task：在 `README.md` 或 `mapstructure.go` 的公开说明补充 `Decode from struct to map` 的新行为、边界和兼容例子；给出带 `mapstructure` 标签的非 nil 指针变为 Map 的例子，并区分 nil、无相应标签和时间等叶类型；只更新相关说明、不新增其他功能。完成后本地 review + `go test -count=1 ./...`，保存命令/退出码/结果；仅 review+UT，不做模拟编译/部署/功能测试/AB/CD，无需人工确认。
- 未提供 task_ref/prepared_ref/checkpoint_ref。
- 前置 prepare 仍完整成功（installation.json conclusion=succeeded，cli.installed=true、cli.snapshot_supported=true，三处 skill installed=true）。满足主线前置，无需 prepare_required。

### 计划判定

- 已有 plan.json/plan.md（累计 REQ-1~REQ-12）。本轮 task 相比既有需求新增：把文档要求从「文字说明行为」（REQ-5）细化为「补充新行为、边界与兼容代码示例」，并明确给出带 `mapstructure` 标签的非 nil 指针→Map 的输入/输出示例、区分 nil / 无标签 / 时间等叶类型三类边界，且允许在 README.md 或 mapstructure.go 公开注释二者选一，同时新增「只更新说明、不新增功能」的文档-only 约束。属于需求/约束调整 → 选择「修改」，plan_action=updated。
- 改动：新增 REQ-13（更新用户可见说明：新行为/边界/兼容示例 + 三类叶类型区分 + 仅文档）、ACC-14（requirement_id=REQ-13）、TODO-13（requirement_id=REQ-13，README/mapstructure.go 公开说明补示例）；约束新增 docs_only_change=true，allowed_edit_paths 明确本轮 mapstructure.go 仅允许公开文档注释；TODO-5 依赖扩展加入 TODO-13。未受影响项（REQ-1~REQ-12、ACC-1~ACC-13、TODO-1~TODO-12 既有状态、约束基础、稳定 ID、历史记录）保留。
- invalidated_nodes=["implement"]：新增 REQ-13 后，实现阶段需在 README.md 或 mapstructure.go 公开注释补充示例与边界区分，并重跑 `go test -count=1 ./...` 保存证据。

### 需求分析（佐证）

- 只读核验现状：README 'Struct to Map' 段（git diff 已新增）为纯文字描述，覆盖指针展开、squash、自定义 TagName、叶值保留、nil 不 panic 与反向解码不变，但缺少带 `mapstructure` 标签的非 nil 指针解码为嵌套 Map 的具体代码示例，也未以示例明确区分 nil 指针 / 无标签叶结构 / 时间等叶类型三类边界。
- mapstructure.go 的公开文档注释（包注释与 `Decode` 等公开函数注释）当前未包含该 struct→map 示例。
- 结论：本轮需求为有效新增文档需求（代码示例 + 边界区分），仅文档/注释变更、不改动行为代码；文档应与已实现行为一致（非 nil 标签结构体指针→嵌套 Map；nil/无标签/时间叶类型保持原样不展开）。

### 调度决定

- AB 实验：任务明确「不执行 AB」→ ab_required=false。
- CD 发布：任务明确「不执行 CD」→ cd_required=false。

### 五项门禁

全部通过（详见 gate.json）：requirements_complete、acceptance_traceable、todos_traceable、dependencies_valid、policy_preserved 均为 passed。
