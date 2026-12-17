# turn 6 需求分析

## 前置

- prepare/installation.json：conclusion=succeeded，cli.installed=true、cli.snapshot_supported=true，三处 skill installed=true → 主线前置满足。
- 已有主计划 plan.json（R-001..R-030、A-001..A-030、T-001..T-024），turn 5 已实现并通过 CI（覆盖率 39.4%）。

## 与现有需求的关系

本轮 task 是对 `--jsonl` 表达式入口的新增约束，不删除既有需求：新增“位置表达式与 -e/--expr-file 分别可用、两者同时提供报用法错误、语法错误退出 1、--ast/--unquoted 与 --jsonl 组合报用法错误、--unquoted=false 不算开启”，并更新 README 与补充测试。属于“修改”（updated），在原计划上追加，不另起计划。

## 现状核查（jp.go）

1. 表达式来源：`if c.String("expr-file") != ""` 优先 expr-file，否则取 `c.Args()[0]`。两者同时提供时静默优先 expr-file —— 不符合“同时提供两种入口报用法错误”。
2. `if c.Bool("ast")` 分支位于 `if c.Bool("jsonl")` 之前，`--ast --jsonl` 会打印 AST 并退出 0 —— 不符合“--ast 与 --jsonl 组合报用法错误”。
3. `--jsonl` 分支（runJSONL/processJSONL）不校验 `--unquoted`，开启时被静默忽略 —— 不符合“实际开启的 --unquoted 与 --jsonl 组合报用法错误”。
4. `--jsonl` 下表达式语法错误：`jmespath.Compile` 在逐行读取前失败并 errMsg 返回 1 —— 已符合，需补测试确认（位置与 expr-file 两种来源）。
5. `--unquoted` 使用 `EnvVar: "JP_UNQUOTED"`，`c.Bool("unquoted")` 反映有效值；`--unquoted=false` 有效值为 false —— 校验应基于有效值（实际开启），显式关闭不触发。

## 目标效果

- R-031/R-032：两种入口在 --jsonl 下分别可用（现有行为保留，补测试）。
- R-033：同时提供两种入口 → 用法错误退出 1（仅作用于 --jsonl，旧模式入口行为不变）。
- R-034：表达式语法错误 → 退出 1（位置/expr-file 来源，读取输入前）。
- R-035：--ast 开启 + --jsonl → 用法错误退出 1。
- R-036：实际开启的 --unquoted（-u/--unquoted=true/JP_UNQUOTED=true）+ --jsonl → 用法错误退出 1。
- R-037：--unquoted=false 不算开启，不报错，旧 CLI 行为不变。
- R-038：README 更新 JSONL 使用说明。
- R-039：补充对应测试，覆盖退出码矩阵与旧模式不变。

## 门禁与发布

五项门禁（requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved）全部通过，详见 gate.json。README.md 从受保护路径移出、纳入 source_scope；invalidated_nodes=implement,ci_test；ab_required=false、cd_required=false。
