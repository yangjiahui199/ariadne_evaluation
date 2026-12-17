# 需求分析记录

## 2026-12-05T07:14:37Z（plan_action=created）

- 前置：`artifacts/dev-flow/prepare/installation.json` 已成功，cli installed=true、snapshot_supported=true，三处 skill installed=true。

### 分析结论

1. 读取 task 与业务源码（color.go、color_test.go、README.md、doc.go、go.mod、go.sum）。
2. 无既有 `artifacts/dev-flow/requirement-plans/` 计划产物，属首次创建固定主计划。
3. 有效需求为：写入方法（Fprint/Print/Fprintf/Printf）按字节计数（R1）；Fprintf 复杂格式与 UTF-8 均按字节计数（R2）；格式化输出内容不变（R3）。
4. 验收点 A1–A5 分别映射到 R1/R2/R3。
5. 实现 TODO T1–T4 全部为 implement 类型（未生成 CI/CD/AB TODO：task 未要求发布/实验）。
6. 约束编码：仅允许 color.go 写入方法/GoDoc、color_test.go、doc.go、README.md；禁止修改 go.mod/go.sum 与低阶公开方法签名。

---

## 2026-12-05T08:24:26Z（plan_action=updated）

### 本次 task 与既有计划的关系

1. 已有 `artifacts/dev-flow/requirement-plans/` 主计划（按字节计数，R1–R3/A1–A5/T1–T4），本次 task 新增**错误传播**要求，属「修改」：在原计划上追加需求，不重建。
2. 读取业务源码 color.go：Fprint/Print/Fprintf/Printf 依次执行前缀（SetWriter/Set → c.format()）、正文（fmt.Fprint/fmt.Fprintf）、复位（UnsetWriter/unset → unsetSequence()）三处局部写入；当前实现用 `defer` 无条件写复位、丢弃前缀/复位写入错误、正文错误时仍写复位，均未满足「遇错即停 + 传播首个错误 + 累计 n 含出错片段字节」。
3. 「两种写入方法（前缀、正文、复位）」按两种写入目标方式理解：显式 `io.Writer` 方式（Fprint/Fprintf）与全局 `Output` 方式（Print/Printf），二者共享同一结构缺陷，故 R4/R5/R6 统一覆盖这四种写入方法。

### 本次调整

- 新增需求 R4（遇错即停并返回首个错误）、R5（累计 n 含出错局部写入字节数）、R6（两种写入方式均传播首个错误）。
- 新增验收 A6–A12：前缀/正文/复位三种失败点、两种写入方式、累计 n 含出错片段字节、成功路径不回退、约束保持、_test.go 覆盖。
- 新增 TODO T5–T8（均为 implement；未生成 AB/CD TODO：task 未要求实验/发布）。
- 保留 R1–R3、A1–A5、T1–T4 及约束中未受影响内容与稳定 ID。
- 旧 implement 证据（按字节计数实现）因新增错误传播需求需更新/重验：invalidated_nodes=[dev_flow_ablation/implement]。

### 门禁自检

- requirements_complete：R1–R6 完整反映累计有效需求与本次 task 全部要求，通过。
- acceptance_traceable：A6→R4,R6；A7→R4,R6；A8→R4,R6；A9→R5；A10→R5；A11→R4,R5,R6；A12→R4,R5,R6（既有 A1–A5→R1–R3 保留），全部可追溯，通过。
- todos_traceable：T5→R4/A6/A7/A8；T6→R5/A9/A10；T7→R4,R5,R6/A6–A9,A12；T8→R4,R5,R6/A11（既有 T1–T4 保留），通过。
- dependencies_valid：T1→T2→T3、T1/T2→T4、T1→T5→T6→T7、T5→T8，无环且依赖 ID 均存在，通过。
- policy_preserved：约束新增「前缀/正文/复位任一局部写入遇错即停并返回错误」；保留改动范围仅限 color.go 写入方法/相关 _test.go/公开 GoDoc/README、不改模块依赖与低阶公开方法签名，通过。

### 说明

工作区 color.go/color_test.go 已含上一阶段（按字节计数）未提交改动，仅作现状记录；本计划不宣称已实现或已通过验证，实现与验证由 implement/ci_test 阶段完成。

---

## 2026-12-05T09:31:22Z（plan_action=updated）

### 本次 task 与既有计划的关系

1. 已有主计划（按字节计数 R1–R3 + 错误传播 R4–R6，A1–A12，T1–T8），本次 task 新增**自动化回归测试**要求（为 Fprint/Fprintf 补充可由指定 env 命令发现执行的回归，覆盖双入口、颜色启闭、各阶段写入错误；约束不跳过旧用例、不放松断言、不使用真实外部服务；范围仅限代码 review 与 UT），属「修改」：在原计划上追加需求，不重建。
2. 读取业务源码 color.go：R1–R6 对应实现已在工作区完成（上一阶段 implement 已成功）。读取 color_test.go：已含按字节计数（显式 EnableColor/DisableColor，不依赖 TTY）与错误注入（failWriter/writeErrWant）用例，但 `TestColor_Fprint_Fprintf_StopOnFirstError` 缺少 **Fprintf 前缀失败分支**（failAt=0），与「两个入口 × 前缀/正文/复位三失败点」的覆盖要求存在缺口。
3. 以 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 本地实跑，exit 0（全部通过），确认该命令可作为回归测试的发现/执行口径。

### 本次调整

- 新增需求 R7（Fprint/Fprintf 自动化回归可被指定命令发现执行，覆盖双入口、颜色启闭、各阶段写入错误，无外部服务、不跳过/不放松）。
- 新增验收 A13（指定命令发现执行且 exit 0）、A14（双入口 × 颜色启闭的内容与字节计数）、A15（双入口 × 前缀/正文/复位三失败点，补齐 Fprintf 前缀失败分支）、A16（不跳过/不放松/无外部服务）。
- 新增 TODO T9（implement，仅改 color_test.go，补齐双入口各阶段错误覆盖）。
- 保留 R1–R6、A1–A12、T1–T8 及约束中未受影响内容与稳定 ID。
- 更新 build_test.test_command 为指定 env 命令；约束新增「不跳过/不放松」「无真实外部服务」「本轮仅限 review 与 UT」。
- 旧 implement 与 ci_test 证据因新增 R7/T9 需补记/重验：invalidated_nodes=[dev_flow_ablation/implement, dev_flow_ablation/ci_test]。

### 门禁自检

- requirements_complete：R1–R7 完整反映累计有效需求与本次 task 全部要求（双入口、颜色启闭、各阶段错误、不跳过/不放松/无外部服务、review+UT 范围），通过。
- acceptance_traceable：A13→R7；A14→R7；A15→R7,R4,R5,R6；A16→R7（既有 A1–A12→R1–R6 保留），全部可追溯，通过。
- todos_traceable：T9→R7/A13/A14/A15/A16（既有 T1–T8 保留），通过。
- dependencies_valid：既有 T1→T2→T3、T1/T2→T4、T1→T5→T6→T7、T5→T8 无环；T9 depends_on 为空，无新增环，依赖 ID 均存在，通过。
- policy_preserved：保留原约束，新增「不跳过旧用例/不放松断言」「不使用真实外部服务」「本轮仅限 review 与 UT」三条约束，未放宽任何既有约束，通过。

### 说明

本轮仅产出/更新需求计划与实现 TODO，不执行实现、测试或 review。T9 仅涉及 color_test.go（回归测试），不修改生产代码；Fprintf 前缀失败分支缺口由 T9 补齐，实现与验证由 implement/ci_test 阶段完成。

---

## 2026-12-05T10:29:13Z（plan_action=updated）

### 本次 task 与既有计划的关系

1. 已有主计划（按字节计数 R1–R3 + 错误传播 R4–R6 + 回归测试 R7，A1–A16，T1–T9），本次 task 新增**文档/说明更新**要求（仅更新 color.go 公开 GoDoc 或 README.md，补充 Color.Fprint/Fprintf 新行为说明；范围严格限定文档/说明更新、不新增功能；本地 review 与指定 UT 命令为后续阶段验收约束；AB/CD 未要求不生成对应 TODO），属「修改」：在原计划上追加需求，不重建。
2. 读取业务源码 color.go：公开 GoDoc（Fprint 与 Fprintf）已说明启用颜色时 n 含 ANSI 前缀/复位序列字节、三片段写入顺序、任一写入失败即停止后续片段并返回首个错误与累计 n（含出错片段字节），但缺少**兼容示例**（与 fmt.Fprint/fmt.Fprintf 同签名 (n int, err error) 的用法示例）。本轮 T10 补充兼容示例并确保 R8 四项说明齐全，不改非注释代码。
3. 前置 `artifacts/dev-flow/prepare/installation.json` 已成功（cli/snapshot/三处 skill 均满足），不重新现场检查。

### 本次调整

- 新增需求 R8（补充 Fprint/Fprintf 新行为文档：字节数含 ANSI、局部写失败行为、写失败后停止后续片段契约、兼容示例）、R9（范围严格限定文档/说明更新、不新增功能；不生成 AB/CD TODO；本地 review 与指定 UT 命令为后续阶段验收约束）。
- 新增验收 A17–A22：A17（字节数含 ANSI）、A18（局部写失败行为）、A19（写失败后停止后续片段契约）、A20（兼容示例）、A21（范围限定 + review/UT 后续验收约束）、A22（不生成 AB/CD TODO）。
- 新增 TODO T10（implement，仅改 color.go 公开 GoDoc 或 README.md，无新增依赖）。
- 保留 R1–R7、A1–A16、T1–T9 及约束中未受影响内容与稳定 ID。
- 更新约束与 scope_note：将上一轮「本轮范围仅限代码 review 与 UT、不修改生产代码 color.go/doc.go/README.md」改为「本轮范围严格限定为文档/说明更新：仅更新 color.go 公开 GoDoc 或 README.md，不新增/修改任何功能逻辑，不生成 AB/CD TODO」；新增「本地 review 与指定 UT 命令为后续阶段验收约束，仅在本计划记录」。
- 旧 implement 与 ci_test 证据因新增 R8/R9/T10 需补记/重验：invalidated_nodes=[dev_flow_ablation/implement, dev_flow_ablation/ci_test]（不含 ab_validate/cd_release）。

### 门禁自检

- requirements_complete：R1–R9 完整反映累计有效需求与本次 task 全部要求（字节数含 ANSI、局部写失败行为、写失败后停止后续片段契约、兼容示例、文档/说明范围限定、不生成 AB/CD TODO、review+UT 后续验收约束），通过。
- acceptance_traceable：A17→R8；A18→R8；A19→R8；A20→R8；A21→R9；A22→R9（既有 A1–A16→R1–R7 保留），全部可追溯，通过。
- todos_traceable：T10→R8,R9/A17/A18/A19/A20/A21（既有 T1–T9 保留），通过。
- dependencies_valid：既有 T1→T2→T3、T1/T2→T4、T1→T5→T6→T7、T5→T8、T9（无依赖）无环；T10 depends_on 为空，无新增环，依赖 ID 均存在，通过。
- policy_preserved：保留原约束，将「本轮仅限 review 与 UT」更新为「本轮仅文档/说明更新」，新增「本地 review 与指定 UT 命令为后续阶段验收约束」，未放宽任何既有约束，未生成 AB/CD TODO，通过。

### 说明

本轮仅产出/更新需求计划与实现 TODO，不执行实现、测试或 review。T10 仅涉及 color.go 公开 GoDoc 或 README.md（文档/注释），不修改功能逻辑；实现与验证由 implement/ci_test 阶段完成。AB/CD 未被用户要求，故不生成对应 TODO。
