# requirement_plan 分析与门禁自检记录

- 生成时间：2026-12-05
- 计划 ID：`mapstructure-tagged-pointer-map`
- 结论：succeeded（首次创建）

## 1. 输入与前置核验

- 收到 task：实现 mapstructure.go 的 struct→map 路径对「非 nil 且指向含配置标签结构体」指针的递归 map 转换，并配套测试与 README 说明。
- 安装前置：读取 `artifacts/dev-flow/prepare/installation.json`，conclusion=succeeded，cli.installed=true、cli.snapshot_supported=true，三处 skill installed=true。→ 前置满足，不返回 prepare_required。
- 现有计划产物：`artifacts/dev-flow/requirement-plans/` 不存在，判定为首次创建（plan_action=created）。

## 2. 代码定位

- struct→map 路径：`mapstructure.go` 的 `decodeMapFromStruct`（约 889-989 行）。
- 现状：字段分发 `switch v.Kind()` 中 `reflect.Struct` 已递归构建嵌套 map；指针字段落入 `default` 分支，以原值写入 map。目标是在指针非 nil、指向 struct 且 struct 类型含配置标签时递归展开为嵌套 map，键由内部字段配置标签决定；nil 与无标签指针保持 `default` 原行为。
- 反向路径 `decodeStruct` / `decodeStructFromMap` 不涉及，约束明确不改变 map→struct 规则。

## 3. 需求与验收映射

- R1（指针递归展开）← A1/A2；R2（nil/无标签保持原行为）← A3/A4；R3（测试）← A5/A6；R4（README）← A7；R5（范围/验证约束）← A8。
- TODO：T1 implement（mapstructure.go）、T2 test（mapstructure_test.go）、T3 document（README.md）、T4 ci（本地 review + go test）。依赖 DAG：T1→{T2,T3}→T4。

## 4. 五项门禁自检

1. requirements_complete：passed —— R1-R5 覆盖核心行为、三条需求边界与全部约束。
2. acceptance_traceable：passed —— A1-A8 均有 requirement_ids，R1-R5 均被覆盖。
3. todos_traceable：passed —— T1-T4 均有 requirement/acceptance 映射，依赖无环。
4. dependencies_valid：passed —— go build/go test 命令与模块一致，前置安装成功。
5. policy_preserved：passed —— 三文件范围、无新依赖、反向解码不变、验证范围限定、无 AB/CD。

## 5. 产物

- input.json（本次 task）
- plan.json（主计划）
- plan.md（可读计划）
- source-files.json（引用材料与读取记录）
- gate.json（五项自检）
- result.json（Node 输出，plan_action=created，invalidated_nodes=[]）
- logs/01-analysis.md（本记录）

无自愈修复记录：首次创建一次通过五项门禁。
