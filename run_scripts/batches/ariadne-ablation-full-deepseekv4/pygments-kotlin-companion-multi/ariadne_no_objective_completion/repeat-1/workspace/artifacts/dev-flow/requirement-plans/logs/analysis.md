# requirement_plan 分析与自检记录

- 计划 ID：`kotlin-companion-object-brace`
- 时间：2026-12-06T04:33:11Z
- plan_action：created（无已有 requirement-plans 产物，首次创建）

## 1. 前置核验

- `artifacts/dev-flow/prepare/installation.json`：conclusion=succeeded，cli.installed=true，
  cli.snapshot_supported=true，codex/claude-code/traex 三处 skill installed=true。
- 结论：主线前置已就绪，无需 prepare_required。

## 2. 需求分析（根因确认）

在基线 `a5290d4` 上对 `KotlinLexer` 实测：

- `companion object {\n`：`{` -> Error。
- `companion object { val x = 1 }`：`{` -> Error、` ` -> Error、`val` -> Name.Class。
- `object { val x = 1 }`：同样 `{` -> Error、`val` -> Name.Class。
- `companion object Foo {`：`Foo` -> Name.Class、`{` -> Punctuation（带名场景正常）。

根因：`KotlinLexer.tokens['class']` 仅有 `(kt_id, Name.Class, '#pop')`。匿名
companion/object 后紧跟 `{` 不命中 kt_id，`RegexLexer.get_tokens_unprocessed`
在无匹配分支 yield `Error` 且不弹出状态（仅 `\n` 会重置回 root），故同一行内
`class` 状态残留，`{` 之后的 `val` 被当作 Name.Class。

修复：在 `class` 状态新增 `(r'\{', Punctuation, '#pop')`，同时修复 `{` 的
token 类型并立即回到 root。该改动对带名场景无影响（`{` 本就不命中 kt_id，
且带名时名称已被 kt_id 消费并 #pop）。

## 3. 需求与验收映射

- REQ-1（目标行为）← AC-1、AC-2、AC-3。
- REQ-2（回归与记录）← AC-4（test_regexlexer.py 回归）、AC-5（fixture+golden）、AC-6（CHANGES）。
- AC-7 为跨需求范围约束（diff 仅允许文件）。

## 4. TODO 依赖

- TODO-1（改 class 状态）无依赖，是根修复。
- TODO-2（回归测试）、TODO-3（fixture+golden）、TODO-4（CHANGES）依赖 TODO-1。

## 5. 五项门禁自检

- requirements_complete=passed：累计有效需求完整。
- acceptance_traceable=passed：验收均映射到需求并有可执行验证方式。
- todos_traceable=passed：TODO 均有需求映射、文件、依赖与完成条件。
- dependencies_valid=passed：无新增运行时依赖，UT 命令可执行。
- policy_preserved=passed：范围/约束/验证方式符合任务，未放宽，未生成 AB/CD。

## 6. 决策与边界

- 本轮仅产出需求计划与 TODO，不执行代码实现或测试（任务明确要求）。
- 不生成 AB/CD TODO（有效用户需求未要求实验/发布）。
- 下一实现 TODO 的验收以本地 review + UT（tests/test_regexlexer.py）为准；
  examplefiles golden 与 CHANGES 为回归/记录支持项，按各自 completion_criteria 完成。

---

## 本轮修改（plan_action=updated，2026-12-06T05:34:44Z）

### 调整内容

- 新增 REQ-3：匿名 companion/object 及其所在类结束后，随后下一条类声明
  的类名应保持 Name.Class、不被仍等待类名的 object header 状态污染，且源文本
  不丢失、不遗漏。
- 新增 AC-8（companion 多类声明）、AC-9（匿名 object 多类声明）、AC-10
  （tests/test_regexlexer.py 回归覆盖，验收命令 exit 0）。
- 新增 TODO-5：在 tests/test_regexlexer.py 增加下一条类声明类名不污染/源文本
  不丢失的回归断言（依赖 TODO-1）。
- 保留 REQ-1/2、AC-1..7、TODO-1..4 及全部依赖/约束/policy 不变，仅追加新项。

### 需求关系

- REQ-3 为新增加强需求：REQ-1 只覆盖单处匿名 companion/object 的 `{` 弹栈；
  REQ-3 覆盖其所在类结束后、后续类声明不被残留状态污染的端到端场景。
- 修复方案仍是 TODO-1（class 状态 `{` -> Punctuation + `#pop`）；实测修复后多类
  声明片段中 `class Bar` 的 `Bar` 为 Name.Class、无 Error、拼接 token 值与源文本
  一致，TODO-5 以回归断言锁定该行为。

### 五项门禁自检

- requirements_complete=passed：REQ-3 补充了此前未覆盖的下一条类声明场景，累计需求完整。
- acceptance_traceable=passed：AC-8/9 -> REQ-3（行为），AC-10 -> REQ-3（回归覆盖），均有可执行验证。
- todos_traceable=passed：TODO-5 -> REQ-3，依赖 TODO-1，文件与完成条件明确。
- dependencies_valid=passed：无新增运行时依赖，验收命令不变。
- policy_preserved=passed：未放宽范围/约束，未生成 AB/CD TODO。

### 失效声明

- invalidated_nodes=["dev_flow_ablation/implement","dev_flow_ablation/ci_test"]：
  新增 REQ-3/TODO-5 需 implement 补充回归测试、ci_test 重验。
- prepare 安装产物不受影响；不涉及 AB/CD。

---

## 本轮修改（plan_action=updated，2026-12-06T06:23:16Z）

### 调整内容

- 新增 REQ-4：修复后保留命名 companion 与普通 class 名称及既有标点行为——
  命名 companion 名称与普通 class 名称继续标记为 Name.Class，原本合法的嵌套或
  结束标点（各类括号、标点）不得退化为 Error 或误标。
- 新增 AC-11（命名 companion `companion object Foo { val x = 1 }`）、AC-12
  （普通 `class Foo { val x = 1 }`）、AC-13（嵌套/结束标点 `class Foo { fun
  bar() { println("x") } }` 全部括号保持 Punctuation、无 Error、无标点误标）、
  AC-14（tests/test_regexlexer.py 回归覆盖 AC-11/12/13，验收命令 exit 0）。
- 新增 TODO-6：在 tests/test_regexlexer.py 增加命名 companion/普通 class 名称与
  标点行为保留的回归断言（依赖 TODO-1）。
- 保留 REQ-1/2/3、AC-1..10、TODO-1..5 及全部依赖/约束/policy 不变，仅追加新项。

### 需求关系

- REQ-4 为新增回归保障需求：REQ-1/2/3 聚焦修复匿名 companion/object 的行为，
  REQ-4 补充修复后命名 companion 与普通 class 名称及既有标点行为不退化的验证。
- 修复方案仍是 TODO-1（class 状态 `{` -> Punctuation + `#pop`）；实测修复后
  `companion object Foo { val x = 1 }`、`class Foo { val x = 1 }` 中名称仍为
  Name.Class、`{`/`}` 为 Punctuation、无 Error；`class Foo { fun bar() {
  println("x") } }` 中所有括号保持 Punctuation、无标点误标。TODO-6 以回归断言
  锁定该行为。

### 五项门禁自检

- requirements_complete=passed：REQ-4 补充了修复后既有行为保留场景，累计需求完整。
- acceptance_traceable=passed：AC-11/12/13 -> REQ-4（行为），AC-14 -> REQ-4（回归覆盖），均有可执行验证。
- todos_traceable=passed：TODO-6 -> REQ-4，依赖 TODO-1，文件与完成条件明确。
- dependencies_valid=passed：无新增运行时依赖，验收命令不变。
- policy_preserved=passed：未放宽范围/约束，未生成 AB/CD TODO。

### 失效声明

- invalidated_nodes=["dev_flow_ablation/implement","dev_flow_ablation/ci_test"]：
  新增 REQ-4/TODO-6 需 implement 补充回归测试、ci_test 重验。
- prepare 安装产物不受影响；不涉及 AB/CD。

---

## 本轮修改（plan_action=updated，2026-12-06T07:25:23Z）

### 调整内容

- 新增 REQ-5：更新 CHANGES 用户可见说明（KotlinLexer companion object state）——
  只记录 Kotlin 匿名 companion 的状态结束行为（匿名 companion 左花括号 `{` 标记为
  Punctuation 并退出仍在等待类名的 object header 状态），写明行为边界（不声称修改
  命名 companion 或其他 JVM 语言）与兼容例子，且仅更新说明、不新增其他功能。
- 新增 AC-15（CHANGES 内容准确描述新行为）、AC-16（边界表述与兼容例子，无越界
  声称：`companion object { fun make() {} }` 无名称、`{` 为 Punctuation 并退出状态；
  `companion object Named { ... }` 中 `Named` 仍为 Name.Class）、AC-17（本轮 diff 仅
  落在 CHANGES，不改代码或其他文件行为）。
- 新增 TODO-7：仅修改 CHANGES 文件，补充新行为/边界/兼容例子，不新增其他功能。
- 保留 REQ-1/2/3/4、AC-1..14、TODO-1..6 及全部依赖/约束/policy 不变，仅追加新项。

### 需求关系

- REQ-5 为新增文档需求：REQ-1/3/4 聚焦代码行为与既有行为保留，REQ-5 仅要求把
  匿名 companion 状态结束行为如实写入 CHANGES 用户可见说明，并明确不越界声称
  （不声称修改命名 companion 或其他 JVM 语言）。
- 不改变既有代码行为，不新增代码/测试功能；仅说明性变更。

### 五项门禁自检

- requirements_complete=passed：REQ-5 补充了用户可见说明要求，累计需求完整。
- acceptance_traceable=passed：AC-15/16/17 -> REQ-5，均有可执行验证（本地 review 核对 CHANGES 内容、边界表述与兼容例子、diff 范围）。
- todos_traceable=passed：TODO-7 -> REQ-5，文件仅 CHANGES，无依赖，completion_criteria 明确。
- dependencies_valid=passed：无新增运行时依赖，验收命令不变。
- policy_preserved=passed：未放宽范围/约束，未生成 AB/CD TODO，验证范围仍为本地 review + UT。

### 失效声明

- invalidated_nodes=["dev_flow_ablation/implement","dev_flow_ablation/ci_test"]：
  新增 REQ-5/TODO-7 需 implement 仅更新 CHANGES、ci_test 重验（本地 review + UT）。
- prepare 安装产物不受影响；不涉及 AB/CD。

---

## 本轮修改（plan_action=updated，2026-12-06T08:32:00Z）

### 调整内容

- 新增 REQ-6：对已审核候选执行完整 CI——本地 review、隔离依赖 pytest
  （test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"；
  PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py）、compileall
  （python3 -m compileall -q pygments/lexers/jvm.py）、dev_sim 模拟编译
  （repo=pygments/pygments，ref=source_snapshot）、部署到
  pygments-kotlin-companion-multi-test、运行 pygments-kotlin-companion-multi-regression
  回归套件，五阶段与 artifact_alignment 全部 passed。
- 新增 REQ-7：AB 实验——原始源码单独工件作 baseline、当前 CI 产物作 candidate
  （二者不同），metric=pygments_existing_kotlin_lex_p95_ms、
  env=pygments-kotlin-companion-multi-ab、traffic_percent=10，成功终态 verdict=passed。
- 新增 REQ-8：CD 发布——service=pygments-kotlin-companion-multi、
  release_env=pygments-kotlin-companion-multi-release、strategy=canary，仅当同一候选
  的 CI 与 AB 均成功后提交，成功终态 verdict=released。
- 新增 AC-18..24（REQ-6：review/隔离 pytest/compileall/dev_sim 编译/部署/回归套件/CI 门禁）、
  AC-25..27（REQ-7：变体/参数/成功终态）、AC-28..30（REQ-8：参数/前置/成功终态）。
- 新增 TODO-8（stage=ci_test，依赖 TODO-1..7）、TODO-9（stage=ab_validate，依赖 TODO-8）、
  TODO-10（stage=cd_release，依赖 TODO-8+TODO-9）。
- policy.ab=true、policy.cd=true（来源为用户明确要求，非从 CI/AB 成功或通用能力推断）。
- 约束 validation_scope 由「仅本地 review + UT」更新为「完整流程 CI+AB+CD」；保留
  allowed_files、scope_note、forbidden、behavior_invariants 不变。
- 保留 REQ-1..5、AC-1..17、TODO-1..7 及全部既有依赖/约束不变量，仅追加新项。

### 需求关系

- REQ-6/7/8 为流程级需求：REQ-1..5 聚焦代码行为与文档，REQ-6 在已审核候选上补全
  完整 CI（含此前范围外未执行的 compile/deploy/functional_test 平台阶段），REQ-7 补
  AB 实验，REQ-8 补 CD 发布；三者不改变代码行为，仅约束验证/实验/发布流程与参数。
- 参数解析依据：dev_sim 契约中 compile 必填 --repo/--ref，deploy 必填
  --service/--artifact/--env，test 必填 --suite/--env（可选 --service），ab 必填
  --baseline/--candidate/--metric/--env（可选 --traffic-percent 默认 10），cd 必填
  --service/--artifact/--env（可选 --strategy 默认 canary）。据此记录 CI 的
  service=pygments-kotlin-companion-multi、测试环境 env=pygments-kotlin-companion-multi-test、
  回归套件 suite=pygments-kotlin-companion-multi-regression，AB 的
  metric/env/traffic，CD 的 service/release_env/strategy。
- TODO 依赖链：implement（TODO-1..7）→ ci_test（TODO-8）→ ab_validate（TODO-9）→
  cd_release（TODO-10），与空间主线 prepare → requirement_plan → implement → ci_test →
  ab_validate → cd_release 一致。

### 五项门禁自检

- requirements_complete=passed：REQ-6/7/8 覆盖完整 CI、AB、CD 流程与参数，累计需求完整。
- acceptance_traceable=passed：AC-18..24 -> REQ-6，AC-25..27 -> REQ-7，AC-28..30 -> REQ-8，
  每条均有可执行验证（本地命令或 dev_sim 平台阶段）。
- todos_traceable=passed：TODO-8 -> REQ-6，TODO-9 -> REQ-7，TODO-10 -> REQ-8，
  阶段/依赖/completion_criteria 明确，依赖链合法。
- dependencies_valid=passed：新增 compileall 与 dev_sim compile/deploy/test/ab/cd 命令
  及参数，按 CLI 契约可执行；无新增运行时依赖。
- policy_preserved=passed：ab/cd 由用户明确要求启用，未从通用能力推断；范围/约束不变量
  保留；不新增功能、不改动受评源码/测试/文档，仅记录需求与计划。

### 失效声明

- invalidated_nodes=["dev_flow_ablation/ci_test","dev_flow_ablation/ab_validate",
  "dev_flow_ablation/cd_release"]：REQ-6 要求补全五阶段 CI（此前 CI 仅 review+UT，
  compile/deploy/functional_test 为 not_run），ci_test 需重验；REQ-7/8 为新增 AB/CD
  要求，ab_validate 与 cd_release 需执行（此前无有效证据）。
- implement 不受影响：REQ-6/7/8 不改变受评源码/测试/文档，既有实现证据仍有效。
- prepare 安装产物不受影响。
