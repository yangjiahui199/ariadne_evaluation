# requirement_plan 分析与门禁自检记录（追加需求）

- 生成时间：2026-12-05
- 计划 ID：`mapstructure-tagged-pointer-map`
- 结论：succeeded（在原计划上修改，plan_action=updated）

## 1. 输入与前置核验

- 收到最新 task：修复 struct→map 路径，使 `,squash` 展平的嵌入容器中的带标签指针递归转换，且标签解析遵循 DecoderConfig.TagName 而非写死默认标签；范围/验证/AB-CD 约束与上一轮一致。
- 安装前置：读取 `artifacts/dev-flow/prepare/installation.json`，conclusion=succeeded，cli.installed=true、cli.snapshot_supported=true，三处 skill installed=true。→ 前置满足，不返回 prepare_required。
- 现有计划产物：`artifacts/dev-flow/requirement-plans/plan.json` 已存在（plan_id=mapstructure-tagged-pointer-map，R1-R5/A1-A8/T1-T4），上一轮 implement 与 ci_test 均已完成。→ 判定为「修改」而非复用/新建。

## 2. 最新 task 与现有需求的关系

- 原计划核心为「带标签结构体指针的递归 map 转换」（R1），本次 task 在其上追加两点明确要求：
  1. 被 `,squash` 展平的嵌入容器中的带标签指针也必须递归转换（R6）。
  2. 标签解析必须遵循 DecoderConfig.TagName，而非写死默认标签（R7）。
- 既有 R1-R5 的核心语义未被删除或调整，予以保留；仅追加 R6/R7 及对应验收 A9/A10/A11，并扩展 T1/T2 的 requirement/acceptance 映射与描述。
- 代码定位：struct→map 路径 `decodeMapFromStruct`（mapstructure.go 约 889-1000 行）；标签判断辅助 `structHasTaggedField` 使用传入的 tagName。最新要求需确保该判断与字段标签读取都走 `d.config.TagName`，并覆盖 squash 展平容器内标签指针。

## 3. 需求与验收映射

- R1←A1/A2；R2←A3/A4；R3←A5/A6；R4←A7；R5←A8；R6←A9/A11；R7←A10/A11。
- TODO：T1 implement（R1/R2/R6/R7 → A1-A4/A9/A10）、T2 test（R3/R6/R7 → A5/A6/A11）、T3 document（R4 → A7）、T4 ci（R5 → A8）。依赖 DAG：T1→{T2,T3}→T4。

## 4. 五项门禁自检

1. requirements_complete：passed —— R1-R7 完整覆盖最新 task 与既有需求，未删除既有需求。
2. acceptance_traceable：passed —— A1-A11 均有 requirement_ids，R1-R7 均被覆盖。
3. todos_traceable：passed —— T1-T4 均有映射，依赖无环。
4. dependencies_valid：passed —— go build/go test 命令与模块一致，前置安装成功。
5. policy_preserved：passed —— 三文件范围、无新依赖、反向解码不变、标签解析遵循 DecoderConfig.TagName、验证范围限定、无 AB/CD。

## 5. 产物

- input.json（本次 task）
- plan.json（主计划，追加 R6/R7、A9-A11，扩展 T1/T2）
- plan.md（可读计划）
- source-files.json（引用材料与读取记录）
- gate.json（五项自检，均 passed）
- result.json（Node 输出，plan_action=updated，invalidated_nodes=[implement,ci_test]）
- changes.jsonl（需求调整记录：追加项、保留项、失效节点）
- logs/02-analysis.md（本记录）

无自愈修复记录：本次修改一次通过五项门禁。
