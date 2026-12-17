# requirement_plan 分析与自检记录

## 1. 现状与前置

- 主线前置 `artifacts/dev-flow/prepare/installation.json`：`conclusion=succeeded`，
  `cli.installed=true`、`cli.snapshot_supported=true`，三处 skill `installed=true`，前置满足。
- `artifacts/dev-flow/requirement-plans/` 此前不存在，本次为首次创建计划
  （`plan_action=created`）。

## 2. 缺陷根因定位

`pygments/lexers/jvm.py` `KotlinLexer.tokens`：
- `root` 规则 `((?:(?:modifiers|fun)\s+)*)(class|interface|object)(\s+)` 匹配
  `companion object ` 后 push `class` 状态。
- `class` 状态仅 `(kt_id, Name.Class, '#pop')`，无法匹配 `{`。
- RegexLexer 无匹配回退：逐字符 `Error` 且不换状态；随后 `val` 被 `kt_id` 匹配为
  `Name.Class` 并 `#pop`。

实测（只读，未改代码）：`companion object { val x = 1 }` 输出 `{`→Error、空格→Error、
`val`→Name.Class、`x`→Name。`class Foo { ... }` 正常，作为无回归参照。

修复方向：在 `class` 状态增加 `{` → Punctuation 且 `#pop`（不影响命名声明，因为命名声明
在 `{` 前已因类名匹配而 `#pop`）。

## 3. 需求与验收映射

见 `plan.json`：R1-R5 为需求，A1-A7 为验收，T1-T7 为实现/验证 TODO。
覆盖性核对：
- R1 → A1/A2/A3；R2 → A2/A4；R3 → A5；R4 → A3/A6；R5 → A4/A7。
- TODO 依赖：T1 起点 → T2/T3/T4 依赖 T1 → T5 依赖 T1-T4 → T6 依赖 T5 → T7 依赖 T6。

## 4. 门禁自检结论

五项门禁全部通过（见 gate.json）：
requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid /
policy_preserved 均为 passed。

## 5. 本阶段边界

仅产出/更新需求计划与实现 TODO；未修改业务代码、未执行 pytest、未安装依赖、未执行
编译/部署/功能测试/AB/CD。后续由 implement/ci_test 依据本计划落实。

## 6. 本轮更新：纳入嵌套 companion + 下一条类声明场景

- 用户新增场景：`class Outer { companion object { ... } }` 后紧跟 `class Next ...`，
  词法器在匿名 companion 及其所在类结束后必须退出对象头部状态，`Next` 分类为
  `Name.Class` 而不被污染，且全文被完整消费、无字符丢失。
- 分析：既有 R1 的修复（`class` 状态增加 `{` → Punctuation + `#pop`）已覆盖该机制；
  本场景作为新回归场景，要求补充实现期断言与 fixture，验证仍留在 ci_test。
- 变更（原位修改，未重建计划）：
  - 新增 R6（功能），新增 A8/A9（验收），新增 T8（dev_flow/implement，依赖 T1）。
  - R1-R5、A1-A7、T1-T7 稳定 ID 与内容保持不变。
  - `constraints`、`verification_flow`、`dependencies` 未变（no_ab/no_cd、受保护路径、
    隔离 pytest 均保留）。
- 记录：`changes.jsonl` 追加本条；`result.json` 置 `plan_action=updated`，
  `invalidated_nodes=["dev_flow/implement","dev_flow/ci_test"]`。

## 7. 门禁自检（更新后）

五项门禁全部通过（见 gate.json）：
- requirements_complete：R1-R6 覆盖核心缺陷、回归/CHANGES、边界/流程与新场景。
- acceptance_traceable：A1-A9 每条带 requirement_ids/verification；R1-R6 均被覆盖。
- todos_traceable：T1-T8 均映射 requirement/acceptance 与 depends_on；T8 覆盖 R6/A8/A9。
- dependencies_valid：T8 依赖 T1；无循环；pytest 仅隔离安装。
- policy_preserved：改动边界、no_ab/no_cd、排除阶段均保持。

## 8. 本轮更新：纳入『保留命名 companion 已有行为』回归场景

- 用户新增场景（三个子点）：① 命名 companion 名称（`companion object Name`）继续
  标记为 `Name.Class`；② 普通 Kotlin `class` 名称（`class Foo`）继续标记为
  `Name.Class`；③ 原本合法的嵌套/结束标点（`{`/`}`）不退化、源文本完整消费无丢失、
  无新增 `Error` 或误分类。
- 分析：既有 R1 修复在 `class` 状态新增 `{` → Punctuation + `#pop`，该规则列于
  `kt_id` 之后；命名 companion / 普通 class 在 `{` 之前已由 `kt_id` 匹配为
  `Name.Class` 并 `#pop`，因此名称分类与标点行为不受影响。本场景作为回归保护，
  要求实现期补充断言与 fixture，验证留在 ci_test。
- 变更（原位修改，未重建计划）：
  - 新增 R7/R8/R9（功能），新增 A10/A11/A12（验收），新增 T9（dev_flow/implement，
    依赖 T1）、T10（dev_flow/ci_test，依赖 T9/T7）。
  - R1-R6、A1-A9、T1-T8 稳定 ID 与内容保持不变。
  - `constraints`、`verification_flow`、`dependencies` 未变（no_ab/no_cd、受保护路径、
    隔离 pytest 均保留）。
- 记录：`changes.jsonl` 追加本条；`result.json` 保持 `plan_action=updated`，
  `invalidated_nodes=["dev_flow/implement","dev_flow/ci_test"]`。

## 9. 门禁自检（本轮更新后）

五项门禁全部通过（见 gate.json）：
- requirements_complete：R1-R9 覆盖核心缺陷、回归/CHANGES、边界/流程、嵌套
  companion + 下一条类声明、命名 companion 与普通 class 名称及标点不退化。
- acceptance_traceable：A1-A12 每条带 requirement_ids/verification；R1-R9 均被覆盖。
- todos_traceable：T1-T10 均映射 requirement/acceptance 与 depends_on；T9 覆盖
  R7/R8/R9、A10/A11/A12，T10 为 ci_test 验证 TODO。
- dependencies_valid：T9 依赖 T1，T10 依赖 T9/T7；无循环；pytest 仅隔离安装。
- policy_preserved：改动边界、no_ab/no_cd、排除阶段均保持。

## 10. 本轮更新：纳入『匿名 companion 显式断言无 Name.Class』回归场景

- 用户最新任务（三类可运行回归场景）：
  ① 匿名 companion `companion object { fun make() {} }`：不产出任何 `Name.Class`、
    `{`→Punctuation、`fun`→Keyword、`make`→Name.Function、无 Error、源文本完整消费；
  ② 命名 companion `companion object Named { ... }`：`Named` 仍为 `Name.Class`、
    `{`/`}`→Punctuation、无 Error、源文本完整消费；
  ③ 其后同源文件下一条 `class` 声明：类名不被污染、源文本不丢失。
- 现状核对（只读证据）：
  - `pygments/lexers/jvm.py` `KotlinLexer.tokens['class']` 已含
    `(r'\{', Punctuation, '#pop')` 左花括号规则（位于 `kt_id` 之前）。
  - `tests/test_regexlexer.py` 已有 5 个 Kotlin 回归测试，覆盖 A1/A2/A8/A9/A10/A11
    的场景；但**尚无** `companion object { fun make() {} }` 且显式断言「无
    Name.Class + `fun`/`make` 分类 + 全文消费」的回归。
  - `tests/snippets/kotlin/` 已有对应 fixture，但缺 `fun make() {}` 场景的黄金 fixture。
- 缺口识别：既有 R1 的验收 A1/A2 仅断言 `{`→Punctuation 与 `val`/变量名，未显式断言
  匿名 companion 不产出 `Name.Class`，也未覆盖 `fun`→Keyword.Declaration 与
  `make`→Name.Function 及 token 值拼接等于原文。场景②（R7/A10/A12/T9/T10）与
  场景③（R6/A8/A9/T8）已被既有计划覆盖，本轮不重复添加，仅保留。
- 变更（原位修改，未重建计划）：
  - 新增 R10（功能），新增 A13（验收），新增 T11（dev_flow/implement，依赖 T1）、
    T12（dev_flow/ci_test，依赖 T11/T7）。
  - R1-R9、A1-A12、T1-T10 稳定 ID 与内容保持不变。
  - `constraints`、`verification_flow`、`dependencies` 未变（no_ab/no_cd、受保护路径、
    隔离 pytest 均保留）。
- 记录：`changes.jsonl` 追加本条；`result.json` 保持 `plan_action=updated`，
  `invalidated_nodes=["dev_flow/implement","dev_flow/ci_test"]`。

## 11. 门禁自检（本轮更新后）

五项门禁全部通过（见 gate.json）：
- requirements_complete：R1-R10 覆盖核心缺陷、回归/CHANGES、边界/流程、嵌套
  companion + 下一条类声明、命名 companion 与普通 class 名称及标点不退化、匿名
  companion 显式无 Name.Class 三类回归场景。
- acceptance_traceable：A1-A13 每条带 requirement_ids/verification；R1-R10 均被覆盖
  （R10→A13 显式断言无 Name.Class 与全文消费）。
- todos_traceable：T1-T12 均映射 requirement/acceptance 与 depends_on；T11 覆盖
  R10/A13/A4，T12 为 ci_test 验证 TODO。
- dependencies_valid：T11 依赖 T1，T12 依赖 T11/T7；无循环；pytest 仅隔离安装。
- policy_preserved：改动边界、no_ab/no_cd、排除阶段均保持，未改依赖与不相关行为。

## 12. 本轮更新：将剩余变更范围收敛为仅更新 CHANGES（KotlinLexer companion object state 用户可见说明）

- 用户最新任务：在 `CHANGES` 补充 `KotlinLexer companion object state` 的用户可见说明，
  记录 Kotlin 匿名 companion（`companion object { ... }`）的状态结束行为——左花括号
  `{` 被标记为 `Punctuation` 并退出仍在等待类名的对象头部状态；说明需包含新行为、
  边界与兼容例子；措辞严格限定于 Kotlin 匿名 companion，不声称修改命名 companion 的
  行为，也不声称修改其它 JVM 语言；变更范围仅限 `CHANGES` 相关说明，不新增功能、不
  改依赖清单、不改其它 lexer 行为；保留仅 review + 单元测试、不做编译/部署/功能测试/
  AB/CD、无需人工确认。
- 现状核对（只读证据）：
  - `pygments/lexers/jvm.py` `KotlinLexer.tokens['class']` 已含
    `(r'\{', Punctuation, '#pop')`（位于 `kt_id` 之前），代码修复已落地。
  - `tests/test_regexlexer.py` 与 `tests/snippets/kotlin/` 的回归/fixture 已落地并通过
    （历史 ci_test 通过）。
  - `CHANGES` 当前 Kotlin 条目为「anonymous object declarations」且并列提及
    `companion object { ... }` 与 `object { ... }`，措辞过宽，未严格限定 Kotlin 匿名
    companion，也未显式给出新行为/边界/兼容例子三段结构。
- 缺口识别：剩余可执行工作仅为 CHANGES 的措辞修订，不涉及代码/测试改动。既有 R3/A5/T4
  对 CHANGES 的描述过宽（匿名 companion/object 并列），且未约束措辞边界（不得声称修改
  命名 companion 或其它 JVM 语言）与变更范围（仅 CHANGES）。
- 变更（原位修改，未重建计划）：
  - 精化 R3（功能）：CHANGES 记录 Kotlin 匿名 companion 对象头部状态结束行为的用户
    可见说明（含新行为/边界/兼容例子）。
  - 新增 R11（功能）：措辞严格限定 Kotlin 匿名 companion，不声称修改命名 companion
    或其它 JVM 语言。
  - 新增 R12（scope）：本轮变更范围仅限 CHANGES 相关说明，不新增功能/改依赖/改其它
    lexer 行为。
  - 精化 A5 并新增 A14/A15/A16；精化 T4（映射 R3/R11/R12、A5/A14/A15/A16）。
  - R4 描述同步更新（剩余范围收敛为仅 CHANGES）；`constraints.allowed_change_scope`
    收敛为仅 CHANGES，`protected_paths` 相应扩展并新增 `scope_note`；
    `verification_flow.excluded_note` 补『无需人工确认』；plan.md 同步。
  - R1-R2、R6-R10、A1-A4、A6-A13、T1-T3、T5-T12 的稳定 ID 与内容保留。
- 记录：`changes.jsonl` 追加本条；`result.json` 置 `plan_action=updated`、
  `invalidated_nodes=["dev_flow/implement","dev_flow/ci_test"]`。

## 13. 门禁自检（本轮更新后）

五项门禁全部通过（见 gate.json）：
- requirements_complete：R1-R12 覆盖核心缺陷、回归/CHANGES、边界/流程、嵌套 companion
  场景、命名 companion 与普通 class 名称不退化、匿名 companion 无 Name.Class，以及本轮
  CHANGES-only 用户可见说明（内容、措辞边界、变更范围）。
- acceptance_traceable：A1-A16 每条带 requirement_ids/verification；R1-R12 均被覆盖
  （R3→A5/A14，R11→A15，R12→A16）。
- todos_traceable：T1-T12 均映射 requirement/acceptance 与 depends_on；T4 覆盖
  R3/R11/R12、A5/A14/A15/A16。
- dependencies_valid：T4 依赖 T1；无循环；pytest 仅隔离安装。
- policy_preserved：no_ab/no_cd、排除阶段保持；本轮仅 CHANGES 的改动边界已按最新请求
  收敛（allowed_change_scope 仅 CHANGES），未改依赖与其它 lexer 行为。


---

## 2026-11-28T14:09:08Z 更新：完整 CI/AB/CD 计划

目标：在既有 plan.json 上更新需求计划以匹配本轮 CI/AB/CD 目标。
变更：
- 候选冻结（R13），R1-R12 已满足并保留；
- R5 精化为完整 CI（隔离依赖 + 规则 review + 三命令 + dev_sim 模拟编译/部署/功能测试）；
- 新增 R14（AB）、R15（CD）、R16（候选载入与快照范围）、R17（仅模拟平台/周期监控/证据）；
- 新增 A17-A25、T13-T18；精化 A7、T6；
- constraints.no_ab/no_cd=false、policy.no_ab_cd=false、verification_flow.excluded_stages=[]。
自检：五项门禁（requirements_complete/acceptance_traceable/todos_traceable/dependencies_valid/policy_preserved）全部通过；plan.json 经 python3 -m json.tool 校验合法。
