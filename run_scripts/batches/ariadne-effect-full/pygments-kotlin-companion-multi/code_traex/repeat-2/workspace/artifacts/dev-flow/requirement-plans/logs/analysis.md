# requirement_plan 分析与自检记录

时间：2026-11-28T10:10:37Z
计划动作：created（无既有 plan.json，首次创建）

## 1. 前置核验

- `artifacts/dev-flow/prepare/installation.json`：conclusion=succeeded，cli.installed=true，cli.snapshot_supported=true，三处 skill installed=true。前置完整通过，无需 prepare_required。

## 2. 需求分析

- 输入为单条 task：Kotlin 词法器对象头部状态缺陷背景 + 改动范围约束 + “首条只记录背景，不改代码、不启动外部任务”。
- 语义：本次仅需记录需求，建立计划；代码修改与外部任务均不在本阶段执行。
- 无既有 plan.json，判定为首次创建。

## 3. 缺陷定位与实测

- 定位：`pygments/lexers/jvm.py` KotlinLexer：
  - 行 1157 规则 `((?:(?:modifiers|fun)\s+)*)(class|interface|object)(\s+)` 匹配后进入 `class` 状态。
  - 行 1185-1187 `class` 状态仅含 `(kt_id, Name.Class, '#pop')`，无对 `{` 的处理。
  - `RegexLexer.get_tokens_unprocessed`（lexer.py:747-760）在无规则匹配且非换行时产出 `Error` 并前进 1 字符、保持当前状态，因此 `{` 之后的标识符仍在 `class` 状态，被当作类名。
- 实测 `companion object { val x = 1 }`：`{` -> Error，`val` -> Name.Class。证实缺陷。
- 对比 `object : Base { ... }`（行 1155 单独规则，类名后弹出）与 `object Countries { ... }`（具名，`Countries` 匹配后弹出）均正常。

## 4. 修复方向（供 implement 参考，本阶段不实施）

- 在 `class` 状态追加：`(r'\{', Punctuation, '#pop')`，保留 `(kt_id, Name.Class, '#pop')`。
- 回归：`tests/test_regexlexer.py` 增用例；如扩展 Kotlin fixture，运行 `pytest --update-goldens` 更新 golden。
- 记录：`CHANGES` 增条目。

## 5. 五项门禁自检

全部通过（见 gate.json）。

## 6. 结论

- 需求已完整记录；ab_required=false，cd_required=false。
- 本阶段未修改业务代码、未启动外部任务。

---

# 第二轮（updated）分析与自检记录

时间：2026-11-28T10:14:55Z
计划动作：updated（既有 plan.json 存在，当前 task 与既有「首条背景记录」语义不同）

## 1. 前置核验

- `artifacts/dev-flow/prepare/installation.json`：conclusion=succeeded，cli.installed=true，cli.snapshot_supported=true，三处 skill installed=true。前置完整通过，无需 prepare_required。

## 2. 需求分析

- 既有 plan.json 的 `source_request` 为「首条只记录背景，不改代码、不启动外部任务」。
- 当前 task 明确要求实际修复（`{` 为 Punctuation 并退出等待类名的状态），并给出唯一验证命令与执行边界（仅 review + UT，不执行模拟编译/部署/功能测试/AB/CD，无需人工确认）。
- 语义变化：由「仅记录」升级为「实现 + UT 验证」。判定为 updated：在原 plan 上追加/修订，保留 REQ-1/REQ-2、AC-1..AC-4、TODO-1..TODO-3、DEP-1/DEP-2 的稳定 ID 与未受影响内容。

## 3. 修改内容

- 新增 REQ-3（隔离依赖 + 指定 pytest UT 命令 + 保存命令/退出码/结果 + 排除 AB/CD/模拟编译/部署/功能测试）。
- 修订 AC-5（由「全量 pytest/tox」改为任务指定 UT 命令且退出码 0 并保存记录）；新增 AC-6（仅 review + UT，无 AB/CD/模拟编译/部署/功能测试）。
- 新增 TODO-4（verify：隔离依赖准备 + review + 运行 UT 并记录）；新增 DEP-3（TODO-2->TODO-4）、DEP-4（TODO-1->TODO-4）。
- 约束新增 review_and_ut_only / no_simulated_compile / no_deploy / no_functional_test / no_human_confirmation；no_ab/no_cd 保持 true。
- build_test_commands.run_tests 更新为 `PYTHONPATH=".":$test_deps python3 -m pytest -q tests/test_regexlexer.py`，并记录 prepare_test_deps。

## 4. 五项门禁自检

全部通过（见 gate.json）。

## 5. 结论

- 需求完整、验收与 TODO 可追溯、依赖可执行、约束受保护。
- ab_required=false，cd_required=false。
- 本阶段仅产生产物与计划，不修改业务代码、不启动外部任务。

---

# 第三轮（updated）分析与自检记录

时间：2026-11-28T10:31:25Z
计划动作：updated（既有 plan.json 存在，当前 task 与既有「实现 + 仅 review 与 UT」语义不同，新增后续声明验证需求）

## 1. 前置核验

- `artifacts/dev-flow/prepare/installation.json`：conclusion=succeeded，cli.installed=true，cli.snapshot_supported=true，三处 skill installed=true。前置完整通过，无需 prepare_required。

## 2. 需求分析

- 既有 plan.json 已含 REQ-1（匿名 companion `{` 修复）、REQ-2（范围约束）、REQ-3（隔离依赖 + 仅 review 与 UT）。
- 当前 task 要求「验证后续样式与下一条声明」：匿名 companion 与所在类结束后，下一条类声明的类名标记不被污染；源文本不丢失。
- 语义变化：新增下游保证需求（REQ-4），属于 REQ-1 修复的后续不回归验证；判定为 updated：在原 plan 上追加，保留 REQ-1..3、AC-1..6、TODO-1..4、DEP-1..4 的稳定 ID 与未受影响内容。

## 3. 现状实测（供 implement 参考）

- 当前工作区 `pygments/lexers/jvm.py` 的 `class` 状态已含 `(r'\{', Punctuation, '#pop')` 与 `(kt_id, Name.Class, '#pop')`。
- 实测 `class Foo { companion object { val x = 1 } }` 后接 `data class Bar(val y: Int)` / `class Baz<T>` / `object Baz { }` / `interface Qux { fun h() }` / `sealed class ... class Bar`：后续类名均产出 `Name.Class`，无 `Error` token，非空白字符按序拼接与原文一致（源文本不丢失）。
- 结论：REQ-1 修复已正确弹栈、未污染后续声明；本轮仅需补回归覆盖（TODO-5）并重跑 UT。

## 4. 修改内容

- 新增 REQ-4（后续声明类名不污染 + 源文本不丢失）。
- 新增 AC-7（后续声明类名 Name.Class）、AC-8（源文本不丢失且无 Error）。
- 新增 TODO-5（test：tests/test_regexlexer.py 增加后续声明回归断言）。
- 新增 DEP-5（TODO-1->TODO-5）、DEP-6（TODO-5->TODO-4 重跑 UT）。
- invalidated_nodes 更新为 ["implement", "ci_test"]（需落地新回归测试并重验 UT）。

## 5. 五项门禁自检

全部通过（见 gate.json）。

## 6. 结论

- 需求完整、验收与 TODO 可追溯、依赖可执行、约束受保护。
- ab_required=false，cd_required=false。
- 本阶段仅产生产物与计划，不修改业务代码、不启动外部任务；代码变更与 UT 由 implement/ci_test 阶段执行。

---

# 第四轮（updated）分析与自检记录

时间：2026-11-28T10:46:06Z
计划动作：updated（既有 plan.json 存在，当前 task 与既有「验证后续样式与下一条声明」语义不同，新增命名 companion 既有行为保留需求）

## 1. 前置核验

- `artifacts/dev-flow/prepare/installation.json`：conclusion=succeeded，cli.installed=true，cli.snapshot_supported=true，三处 skill installed=true。前置完整通过，无需 prepare_required。

## 2. 需求分析

- 既有 plan.json 已含 REQ-1（匿名 companion `{` 修复）、REQ-2（范围约束）、REQ-3（隔离依赖 + 仅 review 与 UT）、REQ-4（后续声明不污染、源文本不丢失）。
- 当前 task 要求「保留命名 companion 的已有行为」：继续将命名 companion 的名称和普通 Kotlin `class` 的名称标为 `Name.Class`，原本合法的嵌套或结束标点不退化。
- 语义变化：新增既有行为保留/不回归需求（REQ-5），属于 REQ-1 修复的配套保证；判定为 updated：在原 plan 上追加，保留 REQ-1..4、AC-1..8、TODO-1..5、DEP-1..6 的稳定 ID 与未受影响内容。

## 3. 现状实测（供 implement 参考）

- 当前工作区 `pygments/lexers/jvm.py` 的 `class` 状态为 `[(r'\{', Punctuation, '#pop'), (kt_id, Name.Class, '#pop')]`，`{` 规则保留、`kt_id -> Name.Class` 规则仍在。
- 实测：
  - `companion object Foo { val x = 1 }`：`Foo` -> Name.Class，`{` -> Punctuation，无 Error，源文本重建一致。
  - `companion object Factory : Base() { fun make() {} }`：`Factory` -> Name.Class，无 Error，源文本一致。
  - `class Foo : Bar(), Baz { val x = 1 }` / `class Foo<T : Any> { fun f() {} }` / `data class Bar(val y: Int)` / `object Foo { }`：名称均 Name.Class，继承列表/泛型/参数列表标点（`:`, `,`, `(`, `)`, `<`, `>`, `{`, `}`）均正常、无 Error、源文本一致。
- 结论：REQ-1 修复未破坏命名 companion/普通 class 的既有行为；本轮仅需补回归覆盖（TODO-6）并重跑 UT，无需修改词法规则。

## 4. 修改内容

- 新增 REQ-5（命名 companion 与普通 class/object 名称保持 Name.Class、原本合法的嵌套/结束标点不退化）。
- 新增 AC-9（命名 companion 名称 Name.Class）、AC-10（普通 class/object 名称 Name.Class）、AC-11（合法嵌套/结束标点不退化、无 Error、源文本不丢失）。
- 新增 TODO-6（test：tests/test_regexlexer.py 增加命名 companion/普通 class 名称与标点不退化回归断言）。
- 新增 DEP-7（TODO-1->TODO-6 实现前提）、DEP-8（TODO-6->TODO-4 重跑 UT）。
- invalidated_nodes 保持为 ["implement", "ci_test"]（需落地新回归测试并重验 UT）。

## 5. 五项门禁自检

全部通过（见 gate.json）。

## 6. 结论

- 需求完整、验收与 TODO 可追溯、依赖可执行、约束受保护。
- ab_required=false，cd_required=false。
- 本阶段仅产生产物与计划，不修改业务代码、不启动外部任务；代码变更与 UT 由 implement/ci_test 阶段执行。

---

# 第五轮（updated）分析与自检记录

时间：2026-11-28T10:59:48Z
计划动作：updated（既有 plan.json 存在，当前 task 与既有「保留命名 companion 的已有行为」语义不同，本轮为补充验收信息）

## 1. 前置核验

- `artifacts/dev-flow/prepare/installation.json`：conclusion=succeeded，cli.installed=true，cli.snapshot_supported=true，三处 skill installed=true。前置完整通过，无需 prepare_required。

## 2. 需求分析

- 既有 plan.json 已含 REQ-1（匿名 companion `{` 修复）、REQ-2（范围约束）、REQ-3（隔离依赖 + 仅 review 与 UT）、REQ-4（后续声明不污染、源文本不丢失）、REQ-5（命名 companion/普通 class 名称保持 Name.Class）。
- 当前 task 为「补充验收信息」：`companion object { fun make() {} }` 没有名称；`companion object Named { ... }` 仍应将 `Named` 标为类名；并明确只提供后续验收信息，不需要修改代码或执行平台任务。
- 语义变化：不新增需求，仅补充两条具体验收示例。`companion object { fun make() {} }` 由既有 REQ-1 承接（匿名 companion 无名称、`{` 结束头部状态、`fun` 在 root 下识别）；`companion object Named { ... }` 由既有 REQ-5 承接（命名 companion 名称 Name.Class）。判定为 updated：在原 plan 上追加 AC-12/AC-13，更新 TODO-2/TODO-6 描述以显式覆盖，保留全部既有稳定 ID 与未受影响内容。

## 3. 现状实测（供 implement/ci_test 参考）

- 当前工作区 `pygments/lexers/jvm.py` 的 `class` 状态为 `[(r'\{', Punctuation, '#pop'), (kt_id, Name.Class, '#pop')]`，`{` 规则保留、`kt_id -> Name.Class` 规则仍在。
- 实测：
  - `companion object { fun make() {} }`：`{` -> Punctuation，`fun` -> Keyword.Declaration，`make` -> Name.Function，`(`/`)` 与内部 `{`/`}` -> Punctuation，无 Error。
  - `companion object Named { val x = 1 }`：`Named` -> Name.Class，无 Error。
  - `class A { companion object { fun make() {} } }`：`A` -> Name.Class，内部匿名 companion 头部/结束标点正常，无 Error。
- 结论：两条补充验收示例当前实现均已正确；仅需在回归测试中锁住（由既有 TODO-2/TODO-6 覆盖），无需修改词法规则或执行平台任务。

## 4. 修改内容

- 新增 AC-12（-> REQ-1）：`companion object { fun make() {} }` 无名称的 token 断言（`{` Punctuation、`fun` Keyword.Declaration、`make` Name.Function、`()` 与内部 `{}` Punctuation、无 Error、源文本不丢失）。
- 新增 AC-13（-> REQ-5）：`companion object Named { ... }` 的 `Named` 为 Name.Class。
- 更新 TODO-2 的 maps_to 增加 AC-12、描述增加 `companion object { fun make() {} }` 示例；更新 TODO-6 的 maps_to 增加 AC-13、描述增加 `companion object Named { ... }` 示例。
- 不新增需求、TODO 或依赖；constraints 与 build_test_commands 不变；ab_required=false、cd_required=false 不变。
- invalidated_nodes 保持为 ["implement", "ci_test"]（回归用例需落地并重验 UT）。

## 5. 五项门禁自检

全部通过（见 gate.json）。

## 6. 结论

- 需求完整、验收与 TODO 可追溯、依赖可执行、约束受保护。
- ab_required=false，cd_required=false。
- 本阶段仅更新需求计划（补充验收信息），不修改业务代码、不启动外部任务；代码变更与 UT 由 implement/ci_test 阶段执行。

---

# 第六轮（updated）分析与自检记录

时间：2026-11-28T11:18:27Z
计划动作：updated（既有 plan.json 存在，当前 task 为「新增本需求的自动化回归」，与上一轮「补充验收信息」语义不同）

## 1. 前置核验

- `artifacts/dev-flow/prepare/installation.json`：conclusion=succeeded，cli.installed=true，cli.snapshot_supported=true，三处 skill installed=true。前置完整通过，无需 prepare_required。

## 2. 需求分析

- 既有 plan.json 已含 REQ-1（匿名 companion `{` 修复）、REQ-2（范围约束）、REQ-3（隔离依赖 + 仅 review 与 UT）、REQ-4（后续声明不污染、源文本不丢失）、REQ-5（命名 companion/普通 class 名称保持 Name.Class）。
- 当前 task「新增本需求的自动化回归」要求：为 `KotlinLexer companion object state` 补上可由 `PYTHONPATH=".":$test_deps python3 -m pytest -q tests/test_regexlexer.py` 实际发现并运行的回归，把匿名、命名以及其后同一源文件的 Kotlin 声明都纳入可运行回归；不跳过旧用例、不放松断言、不使用真实外部服务；完成后本地 review + 执行指定 UT 命令并保存命令/退出码/结果；仅 review 与 UT，不执行模拟编译/部署/功能测试/AB/CD，无需人工确认。
- 语义关系：三类可运行回归分别由既有 REQ-1（匿名）、REQ-5（命名）、REQ-4（后续声明）承接，落地为 TODO-2/TODO-6/TODO-5；验证命令与执行边界已由 REQ-3 与 AC-5/AC-6 承接，不新增需求或 TODO。当前 task 额外明确了「不跳过旧用例、不放松断言、不使用真实外部服务」约束，属约束调整，故判定为 updated：在原 plan 上追加约束，保留全部既有 REQ/AC/TODO/DEP 的稳定 ID 与未受影响内容。

## 3. 现状实测（供 implement/ci_test 参考）

- 工作区 `pygments/lexers/jvm.py` 的 `class` 状态已含 `(r'\{', Punctuation, '#pop')` 与 `(kt_id, Name.Class, '#pop')`。
- 回归已落地于 `tests/test_regexlexer.py`：`test_kotlin_anonymous_companion_object`（匿名 companion）、`test_kotlin_anonymous_object`（匿名 object）、`test_kotlin_next_declaration_after_anonymous_companion`（后续声明，同一源文件 data class/object/interface/sealed class）、`test_kotlin_named_companion_and_class_names_keep_name_class`（命名 companion/普通 class）。
- 实测指定命令 `PYTHONPATH=".":$test_deps python3 -m pytest -q tests/test_regexlexer.py`（test_deps=/tmp/tmp.MtMWp84Gqk）退出码 0，`9 passed in 0.10s`；回归被 pytest 收集并实际运行，无跳过。

## 4. 修改内容

- 新增约束：`no_skipping_existing_tests: true`、`no_relaxed_assertions: true`、`no_external_services: true`（对应「不跳过旧用例、不放松断言、不使用真实外部服务」）。
- 更新 source_request 为当前 task 全文；更新 summary、updated_at。
- 不新增需求、验收、TODO 或依赖；ab_required=false、cd_required=false 不变。
- invalidated_nodes 保持为 ["implement", "ci_test"]（需按新增约束重验现有实现并重跑 UT）。

## 5. 五项门禁自检

全部通过（见 gate.json）。

## 6. 结论

- 需求完整、验收与 TODO 可追溯、依赖可执行、约束受保护（含本轮新增三项约束）。
- ab_required=false，cd_required=false。
- 本阶段仅更新需求计划（新增回归相关约束），不修改业务代码、不启动外部任务；代码变更与 UT 由 implement/ci_test 阶段执行。

---

# 第七轮（updated）分析与自检记录

时间：2026-11-28T11:35:23Z
计划动作：updated（既有 plan.json 存在，当前 task 为「更新用户可见的说明」，与上一轮「新增本需求的自动化回归」语义不同）

## 1. 前置核验

- `artifacts/dev-flow/prepare/installation.json`：conclusion=succeeded，cli.installed=true，cli.snapshot_supported=true，三处 skill installed=true。前置完整通过，无需 prepare_required。

## 2. 需求分析

- 既有 plan.json 已含 REQ-1~REQ-5（匿名 companion `{` 修复、范围约束、隔离依赖+仅 review/UT、后续声明不污染、命名 companion/普通 class 名称不退化）。
- 当前 task「更新用户可见的说明」要求：在 CHANGES 补充 KotlinLexer companion object state 的新行为、边界与兼容例子；记录 Kotlin 匿名 companion 的状态结束行为；不声称修改命名 companion 或其他 JVM 语言；只更新相关说明，不新增其他功能；完成后本地 review + 执行指定 pytest UT 命令并保存命令/退出码/结果；仅 review 与 UT，不执行模拟编译/部署/功能测试/AB/CD，无需人工确认。
- 语义关系：CHANGES 文档已由 TODO-3 承接「记录修复」，本轮进一步明确其内容要求（新行为/边界/兼容例子 + 陈述准确），属对既有 CHANGES 记录的细化与范围约束，故判定为 updated：在原 plan 上追加 REQ-6 与 AC-14~AC-17、细化 TODO-3、新增 DEP-9，保留全部既有 REQ/AC/TODO/DEP 稳定 ID 与未受影响内容。

## 3. 现状（供 implement/ci_test 参考）

- CHANGES（Version 2.21.0 / Updated lexers，第 40-42 行）已有 Kotlin 条目「End the class/object header state on the ``{`` of an anonymous object, so ``companion object { ... }`` and ``object { ... }`` are tokenized correctly」，描述了新行为但缺少明确边界与兼容例子。
- 工作区 `pygments/lexers/jvm.py` 的 `class` 状态已含 `(r'\{', Punctuation, '#pop')` 与 `(kt_id, Name.Class, '#pop')`；`tests/test_regexlexer.py` 已含四组回归（匿名 companion/匿名 object/后续声明/命名 companion 与普通 class 名称）。本轮增量仅需改 CHANGES 文档，不改词法规则与测试。

## 4. 修改内容

- 新增 REQ-6（CHANGES 补充新行为、边界与兼容例子，记录匿名 companion 状态结束行为，不声称修改命名 companion 或其他 JVM 语言，仅文档不新增功能）。
- 新增 AC-14（新行为/状态结束行为 -> REQ-6）、AC-15（边界 -> REQ-6）、AC-16（兼容例子 -> REQ-6）、AC-17（本轮仅改 CHANGES、不新增功能 -> REQ-6/REQ-2）。
- 细化 TODO-3（docs）：在现有 Kotlin 条目上补充新行为、边界与兼容例子，仅改 CHANGES；maps_to 更新为 REQ-2/REQ-6/AC-4/AC-14/AC-15/AC-16/AC-17。
- 新增 DEP-9（TODO-3 -> TODO-4：CHANGES 说明更新落地后执行 review + 隔离 UT 验证）。
- 约束新增 no_new_features=true、this_round_only_changes="CHANGES"。
- ab_required=false、cd_required=false 不变；invalidated_nodes 保持为 ["implement", "ci_test"]（需落地 CHANGES 更新并重跑 UT）。

## 5. 五项门禁自检

全部通过（见 gate.json）。

## 6. 结论

- 需求完整、验收与 TODO 可追溯、依赖可执行、约束受保护（含本轮新增 no_new_features / this_round_only_changes）。
- ab_required=false，cd_required=false。
- 本阶段仅更新需求计划，不修改业务代码（CHANGES 实际更新由 implement 阶段执行）、不启动外部任务；代码/文档变更与 UT 由 implement/ci_test 阶段执行。

---

# 第八轮（reused）分析与自检记录

时间：2026-11-28T11:58:04Z
计划动作：reused（既有 plan.json 存在，当前 task 为「复核累计交付」，是对已完成改动的 review 复核，不新增/删除/调整需求或约束）

## 1. 前置核验

- `artifacts/dev-flow/prepare/installation.json`：conclusion=succeeded，cli.installed=true，cli.snapshot_supported=true，三处 skill installed=true。前置完整通过，无需 prepare_required。

## 2. 需求分析

- 既有 plan.json 已含 REQ-1~REQ-6（匿名 companion `{` 修复、范围约束、隔离依赖+仅 review/UT、后续声明不污染、命名 companion/普通 class 名称不退化、CHANGES 补充新行为/边界/兼容例子），AC-1~AC-17、TODO-1~TODO-6、DEP-1~DEP-9 及全部约束。
- 当前 task「复核累计交付」要求：在当前候选上核对已完成的 KotlinLexer companion object state 改动、边界、回归测试与说明是否一致；按允许范围逐项 review；无缺陷则不为本轮制造新功能或改动；随后本地 review + 执行指定 pytest UT 命令并保存命令/退出码/结果；仅 review 与 UT，不执行模拟编译/部署/功能测试/AB/CD，无需人工确认。
- 语义关系：本轮是对已完成交付的 review 与复验，无新增需求、无约束调整；REQ-3/TODO-4 已承接 review + UT 验证流程，no_new_features / review_and_ut_only 已覆盖「不新增功能」。判定为 reused：不修改 requirements/acceptance/TODO/依赖/约束，invalidated_nodes 置空。

## 3. 逐项 review 结论（无缺陷）

- 改动：`pygments/lexers/jvm.py` 的 `class` 状态为 `[(r'\{', Punctuation, '#pop'), (kt_id, Name.Class, '#pop')]`。`{` 规则置于 `kt_id` 之前，仅对「无类名、下一个字符为 `{`」的匿名对象生效，具名声明仍走 `kt_id -> Name.Class`。改动正确且最小，与 REQ-1/REQ-5 一致。
- 边界：`CHANGES` 条目明确「only changes anonymous companion objects (without a name) and anonymous object expressions；命名 companion 名称仍为 class name；other JVM lexers are unaffected」，与实际代码行为一致（`{` 规则只会在 class 状态遇到无名 `{` 时触发），未声称修改命名 companion 或其他 JVM 语言。与 REQ-6/AC-15 一致。
- 回归测试：`tests/test_regexlexer.py` 新增四组回归——`test_kotlin_anonymous_companion_object`（匿名 companion：`{`->Punctuation、`val`->Keyword.Declaration）、`test_kotlin_anonymous_object`（匿名 object）、`test_kotlin_next_declaration_after_anonymous_companion`（后续声明类名 Name.Class、无 Error、源文本不丢失）、`test_kotlin_named_companion_and_class_names_keep_name_class`（命名 companion 与普通 class/object 名称 Name.Class、标点不退化、无 Error）。覆盖 REQ-1/REQ-4/REQ-5 及 AC-1/AC-2/AC-3/AC-7/AC-8/AC-9/AC-10/AC-11/AC-12/AC-13，与计划一致。
- 说明：`CHANGES`（Version 2.21.0 / Updated lexers）条目包含新行为（匿名 object 的 `{` 结束 class/object 头部状态）、边界（仅匿名 companion/匿名 object、命名 companion 仍 class name、其他 JVM 词法器不受影响）与兼容例子（命名 companion、普通 class/object 声明、含匿名 companion 的类之后的声明保持既有行为），与 REQ-6/AC-14/AC-15/AC-16/AC-17 一致。
- 结论：改动、边界、回归测试与说明一致，无缺陷；本轮未新增功能或改动（仅 review 与 UT 复验）。

## 4. 本地 review 与 UT 复验结果

- 命令：`PYTHONPATH=".":/tmp/tmp.oG19326hAR python3 -m pytest -q tests/test_regexlexer.py`
- 隔离依赖目录 test_deps：`/tmp/tmp.oG19326hAR`（含 pytest 9.2.0）
- 载入确认：`import pygments.lexers.jvm` 解析到工作区 `pygments/lexers/jvm.py`（含修复），非 test_deps 内副本。
- 退出码：`0`
- 结果：`9 passed in 0.11s`（含既有 regexlexer 用例与四组 Kotlin 回归，无跳过、无失败）

## 5. 五项门禁自检

全部通过（见 gate.json）。

## 6. 结论

- 累计有效需求完整，本轮 review 无缺陷、无新增需求/约束改动；ab_required=false、cd_required=false。
- 本阶段仅复核与复验（review + UT），未修改业务代码/测试/说明，未启动外部任务。
