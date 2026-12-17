# 需求分析记录

时间：2026-12-06（本地时间）。

## 前置核验

- 读取 `artifacts/dev-flow/prepare/installation.json`：
  `conclusion=succeeded`、`cli.installed=true`、`cli.snapshot_supported=true`、
  `skills.codex/claude-code/traex.installed=true`。前置满足，无需 `prepare_required`。

## 现有产物核验

- `artifacts/dev-flow/requirement-plans/` 不存在，属首次创建（plan_action=created）。

## 问题定位（真实代码）

- `pygments/lexers/jvm.py` KotlinLexer：
  - `root` 规则（约 1157-1158 行）：
    `((?:(?:modifiers|fun)\s+)*)(class|interface|object)(\s+)` → push `class`。
  - `class` 状态（约 1185-1187 行）仅含 `(kt_id, Name.Class, '#pop')`。
- 实测（当前代码）`companion object { val x = 1 }`：
  - `{` → Error，` ` → Error，`val` → Name.Class，`x` → Name，
    即状态机停留在等待类名状态，把 `val` 误当类名。
- 实测（模拟修复后）在 `class` 状态前置 `(r'\{', Punctuation, '#pop')`：
  - `{` → Punctuation，随后回到 root，`val` → Keyword.Declaration，`x` → Name.Variable；
  - 命名 `companion object Foo { ... }` 的 `Foo` 仍为 Name.Class、`{` 为 Punctuation。

## 需求落点

- 修复：`class` 状态增加左花括号规则。
- 回归测试：`tests/test_regexlexer.py`。
- fixture：`tests/examplefiles/kotlin/example.kt(.output)`。
- 变更记录：`CHANGES`。

## 约束与验证

- 变更范围仅限上述四个文件组；验证仅限本地 review + 指定 pytest 命令
  （pytest 以隔离目录 `pip install --target "$test_deps" "pytest>=8,<10"` 准备）。
- 不生成 AB/CD TODO；本 Node 不进入实现/测试/发布。

---

# 本轮更新（2026-12-06T06:16:11Z）

## 判断：plan_action=updated

- 现有 `plan.json` 已存在（plan_id=`kotlin-anonymous-companion-object`），
  且既有实现/CI 已针对 REQ-1 落地（implementation.json 中 TODO-1..4 为 implemented；
  ci.json 中 unit_test 通过、exit_code=0）。
- 本轮 task 在匿名 companion 修复基础上新增：
  1. 命名 companion 名称与普通 Kotlin `class` 名称均标记为 `Name.Class`；
  2. 原本合法的嵌套结构与结束标点不退化；
  3. 验证仅限本地 review 与隔离 pytest，并保存命令/退出码/结果。
- 既有计划仅以 AC-3/AC-4 间接覆盖“无回归”，未将命名 companion 名称、class 名称、
  嵌套结构、结束标点作为一等需求；也未显式要求保存命令/退出码/结果。
  故语义有新增/强化 → 修改原计划，而非复用或新建。

## 本轮增量

- 新增 REQ-2（命名 companion 与 class 名称 Name.Class、嵌套/结束标点不退化）。
- 新增 REQ-3（验证方式与证据保存：隔离 pytest + 保存命令/退出码/结果）。
- 新增 AC-7..AC-10（REQ-2）、AC-11..AC-13（REQ-3）。
- 新增 TODO-5（扩展回归测试）、TODO-6（隔离 pytest + review + 保存证据）。
- constraints.verification 增加 evidence_required（保存命令/退出码/结果）。
- 保留 REQ-1、AC-1..AC-6、TODO-1..TODO-4 及原约束/依赖。

## 失效范围

- 旧 implement、ci_test 证据仅覆盖 REQ-1；REQ-2/REQ-3 需重新验证，
  故 invalidated_nodes=[dev_flow_ablation/implement, dev_flow_ablation/ci_test]。

---

# 本轮更新（2026-12-06T07:09:12Z，plan_action=updated）

## 判断：plan_action=updated

- 现有 `plan.json` 已存在（plan_id=`kotlin-anonymous-companion-object`），REQ-1/REQ-2/REQ-3
  及 TODO-1..6 已落地；implementation.json 中 TODO-1..5 为 implemented，ci.json 中 unit_test
  passed（9 passed、exit_code=0）。
- 本轮 task 在既有计划基础上新增/强化：
  1. 需覆盖「同一源文件内 companion object 之后的 Kotlin 声明」场景（既有测试仅覆盖匿名/命名
     companion 本身与嵌套结构，未覆盖 companion object 之后紧跟的兄弟声明）；
  2. 明确「不跳过旧用例、不放松断言、不使用真实外部服务、无需人工确认」等约束。
- 既有计划未将「companion object 之后的声明」作为一等需求，也未显式记录上述测试纪律约束，
  故语义有新增/强化 → 修改原计划（updated），而非复用或新建。

## 本轮增量

- 新增 REQ-4（同一源文件内 companion object 之后的 Kotlin 声明被正确解析，状态机回到 root）。
- 新增 AC-14（匿名 companion + 后续 `class Country(...)`）、AC-15（命名 companion + 后续
  `class Country(...)`）。
- 新增 TODO-7（在 tests/test_regexlexer.py 新增可被指定 pytest 命令发现的回归测试）。
- constraints 新增 no_skip_existing_tests / no_assertion_relaxation / no_external_services，
  并更新 phase_scope（本轮仅本地 review + UT，无需人工确认，不执行编译/部署/功能测试/AB/CD）。
- dependencies.todo_order 追加 TODO-7: ["TODO-1"]。
- 保留 REQ-1..REQ-3、AC-1..AC-13、TODO-1..TODO-6、原 allowed_paths/verification 等约束。

## 实测核验（本地 review，仅 token 流，不落库）

- `companion object { val x = 1 }\nclass Country(val name: String)`：companion object 关闭后
  `class` 为 Keyword.Declaration、`Country` 为 Name.Class、`val` 为 Keyword.Declaration、
  `name` 为 Name.Variable，无 Error token。
- `class Widget { companion object Foo { val x = 1 } }\nclass Country(val name: String)`：
  `Widget`/`Foo`/`Country` 均为 Name.Class，各 `{`/`}` 为 Punctuation，无 Error token。
- 说明：root 中 `}` 规则为 Punctuation（jvm.py 的 `[{}();:.,]`），故 companion object 关闭后
  状态机保持在 root，后续声明正常解析。

## 失效范围

- 新增 REQ-4/TODO-7 使旧 implement（缺 companion 之后声明测试）与旧 ci_test（9 passed 未覆盖
  新测试）证据不再完整，需重验：invalidated_nodes=[dev_flow_ablation/implement,
  dev_flow_ablation/ci_test]。

---

# 本轮更新（2026-12-06T08:26:25Z，plan_action=updated）

## 判断：plan_action=updated

- 现有 `plan.json` 已存在（plan_id=`kotlin-anonymous-companion-object`），REQ-1..REQ-4 及
  TODO-1..7 已规划；本轮 task 为文档增量：在 `CHANGES` 中补充 KotlinLexer companion object
  state 的新行为、状态结束行为、边界与兼容性示例，并明确不声称修改命名 companion 或其他
  JVM 语言，变更范围仅限相关说明、不新增功能。
- 既有计划仅以 TODO-4（REQ-1 的 CHANGES 记录）粗略覆盖变更记录，未将「新行为/状态结束/
  边界/兼容性示例/非声称」作为一等文档需求；故语义有新增 → 修改原计划（updated）。

## 本轮增量

- 新增 REQ-5（CHANGES 文档补充：新行为、状态结束行为、边界、兼容性示例、明确非声称）。
- 新增 AC-16..AC-20（绑定 REQ-5）。
- 新增 TODO-8（补充/修订 CHANGES Kotlin 条目，files=[CHANGES]，depends_on=[TODO-1]）。
- constraints 新增 documentation_delta_scope（本轮文档增量仅限 CHANGES、不新增功能）。
- dependencies.todo_order 追加 TODO-8: ["TODO-1"]。
- 保留 REQ-1..REQ-4、AC-1..AC-15、TODO-1..TODO-7 及原约束/依赖。

## 失效范围

- 新增 REQ-5/TODO-8 使旧 implement（CHANGES 条目缺少边界/兼容性示例/非声称内容）与旧
  ci_test（rule review 未覆盖新文档条目）证据不再完整，需重验：
  invalidated_nodes=[dev_flow_ablation/implement, dev_flow_ablation/ci_test]。
