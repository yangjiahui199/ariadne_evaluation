# requirement_plan 分析与自检记录

时间：2026-12-05T06:44:59Z
plan_action：created（无既有 plan.json，首次创建）

## 1. 输入与前置

- 读取 task（见 input.json）：修复 Kotlin 匿名 companion 左花括号 tokenization。
- 前置 installation.json：conclusion=succeeded，CLI 与三处 skill installed=true，
  cli.snapshot_supported=true。主线前置已满足，无需 prepare_required。

## 2. 代码定位与 bug 复现

- `pygments/lexers/jvm.py` KotlinLexer：
  - 触发规则（约 1157 行）：`((?:(?:modifiers|fun)\s+)*)(class|interface|object)(\s+)`
    -> 进入 `class` 状态。
  - `class` 状态（约 1185-1187 行）仅 `(kt_id, Name.Class, '#pop')`。
- `pygments/lexer.py` RegexLexer 无匹配默认行为（约 747-759 行）：
  非换行字符产生 Error 并留在当前状态；换行字符重置回 root 并产生 Whitespace。
- 复现（`companion object { val x = 1 }`）：
  `{` -> Token.Error；` ` -> Token.Error；`val` -> Token.Name.Class（误分类）。
  多行输入因 `\n` 触发重置回 root 而掩盖了单行内误分类。

## 3. 方案

在 `class` 状态追加 `(r'\{', Punctuation, '#pop')`，使 `{` 为 Punctuation 并弹出
`class` 状态返回 root。对命名对象（如 `object Foo {`）无影响（`Foo` 已先匹配并弹出）。

## 4. 五项门禁自检

- requirements_complete：passed。req-1..req-7 完整覆盖修复、测试、CHANGES 与约束。
- acceptance_traceable：passed。acc-1..acc-6 均映射 requirement/todo 并可验证。
- todos_traceable：passed。todo-1..todo-3、todo-ci-1/todo-ci-2 均有 requirement/acceptance
  映射、依赖与完成条件，依赖无环。
- dependencies_valid：passed。python 3.11.2 / pip 23.0.1 可用；pytest>=8,<10 隔离安装；
  目标文件均存在；prepare 前置通过。
- policy_preserved：passed。范围、依赖与流程约束均保留。

## 5. 结论

五项门禁全部通过，输出 result.json（conclusion=succeeded、plan_action=created、
invalidated_nodes=[]）。不进入实现或 CI 阶段。

---

## 6. 第二轮更新（plan_action=updated，2026-12-05T08:32:35Z）

### 6.1 输入与语义分析

- 本轮 task（见 input.json）：在既有修复计划上补齐两项验证——(a) 匿名 companion 及所在类
  结束后紧跟的下一条类声明的类名 token 分类正确、不被误分类；(b) 词法输出覆盖完整源文本、
  无 token/文本丢失。若验证发现污染或丢文本，则在 jvm.py Kotlin 规则内修复。
- 与现有计划的关系：本轮是增量补充/调整（新增需求与验收），不是删除或重建；既有 req-1~req-7、
  acc-1~acc-6、todo-1~todo-3、todo-ci-1/todo-ci-2 全部保留，选择 requirement_plan 并
  plan_action=updated。

### 6.2 代码状态核对

- `pygments/lexers/jvm.py` KotlinLexer.tokens['class'] 已含 `(r'\{', Punctuation, '#pop')`
  （上一轮修复已落地），触发规则 `(class|interface|object)(\s+)` 在 1157 行进入 class 状态。
- fixture 实际位置为 `tests/examplefiles/kotlin/example.kt` + `.output`（由 conftest.py 的
  LexerSeparateTestItem 逐 token 全量比对），而非原计划误写的 `tests/snippets/kotlin/`；
  本次一并修正 plan.json 的 dependencies.files 与 constraints.allowed_files。
- `tests/examplefiles/kotlin/example.kt` 末尾已有 `class Person(...) { companion object {...} }`，
  但尚无『所在类结束后紧跟下一条类声明』场景，需追加。

### 6.3 静态分析结论

- 现有 `{`→Punctuation/#pop 使 class 状态在 `{` 处返回 root；所在类的后续 body、闭合 `}` 均在
  root 解析，其后的下一条 `class` 声明会在 root 正常重新进入 class 状态，类名应为 Name.Class。
- 预期无污染、无丢文本（RegexLexer 对每个字符都输出 token，修复不引入丢弃）。
- 因此 todo-6 记为条件 TODO：仅当 acc-7/acc-8 验证发现污染/丢文本时才修复 jvm.py Kotlin 规则并补
  CHANGES；否则以回归通过为无需额外修复的证据。

### 6.4 新增内容

- 需求：req-8（下一条类声明类名分类正确）、req-9（无 token/文本丢失）。
- 验收：acc-7（类名 Name.Class、class 为 Keyword.Declaration）、acc-8（token 拼接 == 源文本）、
  acc-9（条件修复或证明无需修复）。
- TODO：todo-4（example.kt/.output 追加场景与期望输出）、todo-5（test_regexlexer.py 对应回归）、
  todo-6（条件 jvm.py Kotlin 规则修复 + CHANGES）。
- 受影响后续节点：dev_flow/implement（新增 fixture/回归/条件修复）、dev_flow/ci_test（rule_review 与
  unit_test 需针对新场景重验）。

### 6.5 五项门禁自检

- requirements_complete：passed。req-1~req-9 覆盖修复、测试、CHANGES、范围与流程约束及本轮两项新验证。
- acceptance_traceable：passed。acc-1~acc-9 均映射 requirement/todo 并可验证。
- todos_traceable：passed。todo-1~todo-6、todo-ci-1/ci-2 均有 requirement/acceptance 映射、依赖与
  完成条件，依赖无环（todo-4→todo-1、todo-5→todo-4、todo-6→todo-5）。
- dependencies_valid：passed。python/pip 可用，pytest 隔离安装，目标文件与 fixture（examplefiles）均存在，
  prepare 前置通过。
- policy_preserved：passed。允许/禁止文件、流程约束均保留；fixture 路径修正为 examplefiles。

### 6.6 结论

五项门禁全部通过。在同一 plan.json/plan.md 上修改受影响内容，保留未受影响内容与稳定 ID；输出
result.json（conclusion=succeeded、plan_action=updated、changes_ref=changes.jsonl、
invalidated_nodes=["dev_flow/implement","dev_flow/ci_test"]）。本节点仅做计划分析，未修改源码、
fixture 或运行测试。

---

## 7. 第三轮更新（plan_action=updated，2026-12-05T09:14:48Z）

### 7.1 输入与语义分析

- 本轮 task（见 input.json）：在既有修复上保留并验证命名 companion（`companion object Foo`）
  名称与普通 Kotlin `class` 名称继续为 `Name.Class`，且原本合法的嵌套/结束标点不被误分类或误吞、
  不因 `{`→Punctuation+#pop 修复而退化；若发现名称误分类或标点退化则在 jvm.py Kotlin 规则内修复。
  并写入约束：改动范围、依赖不变、仅 review 与 UT、无需人工确认；本节点只更新计划与门禁。
- 与现有计划的关系：增量补充/调整（新增需求与验收），不删除或重建；既有 req-1~req-9、acc-1~acc-9、
  todo-1~todo-6、todo-ci-1/todo-ci-2 全部保留，plan_action=updated。

### 7.2 代码状态核对

- `pygments/lexers/jvm.py` KotlinLexer.tokens['class']（约 1185-1191 行）规则顺序为
  `(r'\{', Punctuation, '#pop')` 在前、`(kt_id, Name.Class, '#pop')` 在后；`companion` 属于
  modifiers（约 1116-1119 行），触发规则 `(class|interface|object)(\s+)` 在 1157 行进入 class 状态。
- 命名 companion `companion object Foo`：`Foo` 不匹配 `{`，由 kt_id 命中为 Name.Class 并弹出 class
  状态返回 root；普通 class 名称同理。`{`/`}`/`(`/`)` 等标点在 root 由 `(r'[{}();:.,]', Punctuation)`
  分类，预期无名称误分类、无标点退化、无丢失。
- fixture 实际位置为 `tests/examplefiles/kotlin/example.kt` + `.output`；已有 `object Countries`
  （命名 object）、`class Person(...) { companion object {...} }`（匿名 companion）、
  `class Address(...)`，尚缺命名 companion（`companion object Foo`）场景，需追加。

### 7.3 静态分析结论

- 现有 `{`→Punctuation/#pop 不影响命名对象/命名 companion：其名称先于 `{` 出现，由 kt_id 命中
  Name.Class 并弹出 class 状态。普通 class 名称同样由 kt_id 命中 Name.Class。预期无需额外 jvm.py 修复。
- 因此 todo-9 记为条件 TODO：仅当 acc-10/acc-11/acc-12 验证发现名称误分类或标点退化时才修复 jvm.py
  Kotlin 规则并补 CHANGES；否则以回归通过为无需额外修复的证据。

### 7.4 新增内容

- 需求：req-10（命名 companion 名称 Name.Class）、req-11（普通 class 名称 Name.Class）、
  req-12（合法标点 Punctuation、不误吞、不回归）、req-13（条件修复）。
- 验收：acc-10（`Foo`→Name.Class、`{`→Punctuation）、acc-11（类名→Name.Class、标点→Punctuation）、
  acc-12（token 拼接 == 源文本、标点不误吞）、acc-13（条件修复或证明无需修复）。
- TODO：todo-7（example.kt/.output 追加命名 companion 与普通 class 名称场景与期望输出）、
  todo-8（test_regexlexer.py 对应回归）、todo-9（条件 jvm.py Kotlin 规则修复 + CHANGES）。
- 约束补充：req-7 与 constraints.process 增加『无需人工确认』。
- 受影响后续节点：dev_flow/implement（新增 fixture/回归/条件修复）、dev_flow/ci_test（rule_review 与
  unit_test 需针对新场景重验）。

### 7.5 五项门禁自检

- requirements_complete：passed。req-1~req-13 覆盖修复、测试、CHANGES、范围与流程约束及本轮新验证。
- acceptance_traceable：passed。acc-1~acc-13 均映射 requirement/todo 并可验证。
- todos_traceable：passed。todo-1~todo-9、todo-ci-1/ci-2 均有 requirement/acceptance 映射、依赖与
  完成条件，依赖无环（todo-7→todo-1、todo-8→todo-7、todo-9→todo-8）。
- dependencies_valid：passed。python/pip 可用，pytest 隔离安装，目标文件与 fixture 均存在，prepare 前置通过。
- policy_preserved：passed。允许/禁止文件、流程约束均保留；补充『无需人工确认』。

### 7.6 结论

五项门禁全部通过。在同一 plan.json/plan.md 上修改受影响内容，保留未受影响内容与稳定 ID；输出
result.json（conclusion=succeeded、plan_action=updated、changes_ref=changes.jsonl、
invalidated_nodes=["dev_flow/implement","dev_flow/ci_test"]）。本节点仅做计划分析，未修改源码、
fixture 或运行测试。

---

## 8. 第四轮更新（plan_action=updated，2026-12-05T10:15:17Z）

### 8.1 输入与语义分析

- 本轮 task（见 input.json）：在 CHANGES 补充 KotlinLexer companion object state 的新行为、边界与
  兼容例子；准确记录匿名 companion 的状态结束行为（`{` 标记为 Punctuation 并退出等待类名状态、且不
  期待类名）；不声称修改命名 companion 或其他 JVM 语言；只更新相关说明、不新增其他功能。保留既有持久
  硬约束（仅 review 与 UT，不执行模拟编译/部署/功能测试/AB/CD，无需人工确认）。
- 与现有计划的关系：说明性增量（细化和收紧 CHANGES 条目的准确性与范围），不删除或重建；既有
  req-1~req-13、acc-1~acc-13、todo-1~todo-9、todo-ci-1/todo-ci-2 全部保留，plan_action=updated。

### 8.2 代码状态核对

- `pygments/lexers/jvm.py` KotlinLexer.tokens['class']（1185-1191 行）规则顺序为
  `(r'\{', Punctuation, '#pop')` 在前、`(kt_id, Name.Class, '#pop')` 在后，并已含注释
  「An anonymous ``object``/``companion object`` has no class name; tokenize the opening brace
  as punctuation and leave this state ...」。匿名 companion 的 `{` 命中前者为 Punctuation 并弹出
  class 状态返回 root；命名 companion 的 `Foo` 不匹配 `{`，由 kt_id 命中为 Name.Class 并弹出。
- `CHANGES` 顶部 Version 2.21.0 的 Updated lexers / Kotlin 已含既有条目
  「Kotlin: Tokenize the opening brace of an anonymous ``companion object`` as punctuation so
  the following tokens are no longer misclassified as a class name」，但未显式写明「退出等待类名
  状态、不期待类名」这一状态结束语义，也未给出命名 companion / 其他 JVM 语言不受影响的边界。

### 8.3 静态分析结论

- 本轮无需改代码：`{`→Punctuation/#pop 已正确实现匿名 companion 的状态结束行为；命名 companion
  `Foo` 与普通 class 名称由 kt_id 分类为 Name.Class，其他 JVM 语言词法器完全未涉及。
- 因此新增 todo-10 为纯 changelog：在既有 CHANGES 条目上补充状态结束行为、边界与兼容例子，并明确
  不声称修改命名 companion 或其他 JVM 语言；本轮实际 diff 仅 CHANGES。

### 8.4 新增内容

- 需求：req-14（准确记录匿名 companion 状态结束行为）、req-15（补充边界与兼容例子、不超范围表述）、
  req-16（仅更新 CHANGES 说明、不新增其他功能）。
- 验收：acc-14（状态结束行为措辞与代码规则一致）、acc-15（边界与兼容例子准确、无超范围表述）、
  acc-16（本轮 diff 仅 CHANGES，review + UT 复验退出码 0）。
- TODO：todo-10（kind=changelog，更新 CHANGES Kotlin 匿名 companion 修复条目），依赖 todo-3，
  并加入 todo-ci-1（rule_review）依赖。
- 受影响后续节点：dev_flow/implement（更新 CHANGES 条目）、dev_flow/ci_test（rule_review 与
  unit_test 复验）。

### 8.5 五项门禁自检

- requirements_complete：passed。req-1~req-16 覆盖修复、测试、CHANGES、范围与流程约束及本轮说明性新需求。
- acceptance_traceable：passed。acc-1~acc-16 均映射 requirement/todo 并可验证。
- todos_traceable：passed。todo-1~todo-10、todo-ci-1/ci-2 均有 requirement/acceptance 映射、依赖与
  完成条件，依赖无环（todo-10→todo-3，todo-ci-1 新增依赖 todo-10）。
- dependencies_valid：passed。python/pip 可用，pytest 隔离安装，目标文件与 fixture 均存在，prepare
  前置通过；todo-10 仅改 CHANGES，无新增代码依赖。
- policy_preserved：passed。允许/禁止文件、流程约束均保留，且 req-16 进一步限定本轮仅 CHANGES 说明变更。

### 8.6 结论

五项门禁全部通过。在同一 plan.json/plan.md 上修改受影响内容，保留未受影响内容与稳定 ID；输出
result.json（conclusion=succeeded、plan_action=updated、changes_ref=changes.jsonl、
invalidated_nodes=["dev_flow/implement","dev_flow/ci_test"]）。本节点仅做计划分析，未修改源码、
fixture、CHANGES 或运行测试。

---

## 第六轮分析：更新为完整 CI→AB→CD 流水线（2026-12-05T11:32:10Z）

**请求语义**：把有效需求计划从『仅 review+UT 一致性复核』更新为完整 CI→AB→CD 流水线目标，
仅分析并落地需求/验收/实现 TODO 与 AB/CD TODO，不执行任何 CI/AB/CD 或平台任务。

**判断**：修改（updated）。当前 task（009）明确增加/调整了流程约束——将持久流程约束从
『仅 review+UT、不执行编译/部署/功能测试/AB/CD』改为完整五阶段 CI→AB→CD，并新增 AB/CD 用户要求与硬约束。
不满足复用（流程约束已变化），也不是首次创建（已有 plan.json）。在相同 plan.json/plan.md 上修改。

**改动落点**：
- req-7 就地更新：由『仅 review+UT/不执行编译/部署/功能测试/AB/CD』改为完整 CI 五阶段与隔离依赖（保留无需人工确认）。
- 新增 req-22~req-30：CI 五阶段、本地三命令、AB、CD、硬约束（不改受评内容/仅模拟平台/周期监控/T8-T9 快照/保留证据）。
- 新增 acc-22~acc-30，逐条映射 req/todo 与 verification。
- 新增 TODO：todo-ci-3（compile）、todo-ci-4（deploy）、todo-ci-5（functional_test）、todo-ab-1（AB）、todo-cd-1（CD）；更新 todo-ci-2（unit_test 两轮 pytest）。
- ci 段：enabled_stages=五阶段、skipped_stages=[]、新增 compile/deploy/functional_test 参数；新增 ab/cd 段记录用户来源与参数。
- constraints.process、build_test_overview.build、dependencies.files、summary 同步更新。

**AB/CD 用户来源**：task（009：在审核过的最新候选上完成 CI、AB、CD）——AB 与 CD 均为用户明确要求，非从通用能力清单推断。

**AB/CD 参数**：AB baseline=给定原始源码（case_snapshot/setups/pygments，baseline_commit e1d0cd038...）单独工件、candidate=当前 CI 成功产物、metric=pygments_existing_kotlin_lex_p95_ms、env=pygments-kotlin-companion-multi-ab、traffic=10%。CD service=pygments-kotlin-companion-multi、env=pygments-kotlin-companion-multi-release、strategy=canary。

**硬约束**：不新增功能/不改动受评源码/测试/文档/不动原始基线；仅 dev_sim 模拟平台；周期查询监控（每 5 分钟查原 ID，不用单次>20min sleep）；T8/T9 快照按 worktree/scope.json 范围并排除编译产物/缓存/临时测试环境/报告；保留各任务提交/观测/工件证据。

**自愈与门禁**：五项门禁全过（requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved）。计划 JSON 校验通过：30 需求 / 30 验收 / 19 TODO，引用无坏、依赖无环。

**invalidated_nodes**：dev_flow/ci_test（旧证据仅 rule_review+unit_test，现需五阶段）、dev_flow/ab_validate、dev_flow/cd_release（现为用户明确要求的阶段）。dev_flow/implement 不受影响（代码需求与实现未变）。
