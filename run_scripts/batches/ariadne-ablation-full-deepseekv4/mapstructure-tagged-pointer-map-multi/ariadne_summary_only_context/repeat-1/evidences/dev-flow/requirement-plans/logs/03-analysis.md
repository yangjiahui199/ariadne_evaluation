# requirement_plan 分析与门禁自检记录（追加叶值保留与 nil 安全）

- 生成时间：2026-12-05
- 计划 ID：`mapstructure-tagged-pointer-map`
- 结论：succeeded（在原计划上修改，plan_action=updated）

## 1. 输入与前置核验

- 收到最新 task：struct→map 路径须保留时间类型、标量指针及无对应标签的叶结构（不解引用展开），nil 指针转换不得 panic，同时保持原 map→struct 行为不变；验收须覆盖叶值保留、nil 安全与反向解码无回归；同步更新 mapstructure_test.go 与 README.md；范围仅限 mapstructure.go 的 struct→map 路径、mapstructure_test.go、README.md；不得引入依赖、不得改变反向解码规则；无 AB/CD。
- 安装前置：读取 `artifacts/dev-flow/prepare/installation.json`，conclusion=succeeded，cli.installed=true、cli.snapshot_supported=true，三处 skill installed=true。→ 前置满足，不返回 prepare_required。
- 现有计划产物：`artifacts/dev-flow/requirement-plans/plan.json` 已存在（plan_id=mapstructure-tagged-pointer-map，R1-R7/A1-A11/T1-T4），上一轮 implement 与 ci_test 已完成。→ 判定为「修改」而非复用/新建。

## 2. 最新 task 与现有需求的关系

- 原计划核心为「带标签结构体指针的递归 map 转换」（R1），并已含 nil/无标签保持原行为（R2）与反向解码不变约束（R5）。本次 task 在其上追加两点明确要求：
  1. 叶值保留（R8）：时间类型、标量指针、无对应标签的叶结构不解引用、不递归展开为嵌套 map，作为叶子值原样保留。
  2. nil 指针安全（R9）：nil 指针（含 `,squash` 嵌入容器内 nil 指针）转换不得 panic。
- 反向解码无回归由既有 A8（R5，map→struct 反向解码规则不变、现有测试全部通过）覆盖，未新增重复约束。
- 既有 R1-R7 的核心语义未被删除或调整，予以保留；仅追加 R8/R9 及对应验收 A12-A17，并扩展 T1/T2/T3 的 requirement/acceptance 映射与描述。
- 代码定位：struct→map 路径 `decodeMapFromStruct`（mapstructure.go 约 889-1000 行）；递归展开判断在指针分发分支（约 943-952 行）使用 `structHasTaggedField`，`case reflect.Struct` 分支负责嵌套 map 构建。最新要求需确保该展开逻辑不覆盖时间类型/标量指针/无标签叶结构，并保证 nil（含 squash）不 panic。

## 3. 需求与验收映射

- R1←A1/A2；R2←A3/A4；R3←A5/A6/A16；R4←A7/A17；R5←A8；R6←A9/A11；R7←A10/A11；R8←A12/A13/A14/A16/A17；R9←A15/A16/A17。
- TODO：T1 implement（R1/R2/R6/R7/R8/R9 → A1-A4/A9/A10/A12-A15）、T2 test（R3/R6/R7/R8/R9 → A5/A6/A11/A16）、T3 document（R4/R8/R9 → A7/A17）、T4 ci（R5 → A8）。依赖 DAG：T1→{T2,T3}→T4。

## 4. 五项门禁自检

1. requirements_complete：passed —— R1-R9 完整覆盖最新 task 与既有需求，未删除既有需求。
2. acceptance_traceable：passed —— A1-A17 均有 requirement_ids，R1-R9 均被覆盖；反向解码无回归由 A8 覆盖。
3. todos_traceable：passed —— T1-T4 均有映射，依赖无环。
4. dependencies_valid：passed —— go build/go test 命令与模块一致，前置安装成功。
5. policy_preserved：passed —— 三文件范围、无新依赖、反向解码不变、标签解析遵循 DecoderConfig.TagName、叶值保留与 nil 安全、验证范围限定、无 AB/CD。

## 5. 产物

- input.json（本次 task）
- plan.json（主计划，追加 R8/R9、A12-A17，扩展 T1/T2/T3）
- plan.md（可读计划）
- source-files.json（引用材料与读取记录）
- gate.json（五项自检，均 passed）
- result.json（Node 输出，plan_action=updated，invalidated_nodes=[implement,ci_test]）
- changes.jsonl（需求调整记录：追加项、保留项、失效节点）
- logs/03-analysis.md（本记录）

无自愈修复记录：本次修改一次通过五项门禁。
