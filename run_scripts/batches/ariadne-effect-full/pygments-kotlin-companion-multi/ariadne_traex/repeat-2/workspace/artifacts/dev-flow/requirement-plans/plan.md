# 需求计划：Kotlin 匿名 companion 左花括号标记修复

- 计划 ID：`requirement-plan-kotlin-companion-brace`
- 状态：`ready`（已更新）
- 业务根目录：`.`（项目根）
- 生成时间：2026-11-28
- 更新时间：2026-11-28

## 摘要

修复 Pygments Kotlin 词法器在对象头部状态的左花括号缺陷：`companion object { ... }`
中的 `{` 目前被回退为 `Error`，且词法器仍停留在等待类名的 `class` 状态，导致后续
`val` 被误当作类名（`Name.Class`）。修复后 `{` 应标记为 `Punctuation` 并退出对象头部
状态，使后续标记按 `root` 规则正常分词。

本轮补充场景：`class Outer { companion object { ... } }` 后紧跟下一条类声明
`class Next ...` 时，词法器在匿名 companion 及其所在类体结束后必须退出对象头部状态，
使 `Next` 的类名被正确分类为 `Name.Class` 而不被污染，且全部源文本被完整消费、无
字符丢失、无 `Error` token。

再补一轮『保留命名 companion 已有行为』回归场景：命名 companion 的名称（如
`companion object Name` 的 `Name`）与普通 Kotlin `class` 的名称（如 `class Foo` 的
`Foo`）继续标记为 `Name.Class`；原本合法的嵌套/结束标点（`{`/`}`）不退化；源文本
完整消费无丢失、无新增 `Error` 或误分类。

再补一轮『匿名 companion 显式断言无 Name.Class』回归场景：对
`companion object { fun make() {} }`，整个 token 流不产出任何 `Name.Class` 类名标记
（尤其 `make` 不得被误当类名），`{` 为 `Punctuation`、`fun` 为
`Keyword.Declaration`（Keyword 家族）、`make` 为 `Name.Function`、无 `Error`，且
token 值按序拼接等于原始源文本（完整消费无丢失）。命名 companion
`companion object Named { ... }` 与普通 class 名称继续 `Name.Class`、其后同源文件
下一条 `class` 声明类名不被污染、全文不丢失的既有回归保持不变。

此前一轮将剩余变更范围收敛为仅更新 `CHANGES`：在 CHANGES 补充 `KotlinLexer companion
object state` 的用户可见说明，记录 Kotlin 匿名 companion（`companion object { ... }`）
的状态结束行为——左花括号 `{` 被标记为 `Punctuation` 并退出仍在等待类名的对象头部
状态；说明需包含新行为、边界与兼容例子；措辞严格限定于 Kotlin 匿名 companion，不
声称修改命名 companion 的行为，也不声称修改其它 JVM 语言；不新增任何其他功能、不
改动依赖清单或其它 lexer 行为。

本轮将验证范围从『仅 review+UT』扩展为完整 CI 并纳入 AB/CD：

- **候选冻结**：不新增功能、不改动受评源码/测试/文档（`pygments/lexers/jvm.py`、
  `tests/test_regexlexer.py`、`tests/snippets/kotlin/`、`CHANGES` 等），仅可修复本地
  测试工具或环境问题且不动原始基线；既有代码改动需求 R1-R12 视为已满足并保留。
- **完整 CI**：保留规则 review 与三条本地命令（pytest、compileall、再次 pytest），
  并新增 dev_sim 模拟编译 `pygments/pygments`、部署同一候选工件到
  `pygments-kotlin-companion-multi-test`、就绪后运行
  `pygments-kotlin-companion-multi-regression` 套件（服务 `pygments-kotlin-companion-multi`）。
- **AB**：仅在本轮同一候选整套 CI 成功后提交；基线=给定原始源码单独工件、指标
  `pygments_existing_kotlin_lex_p95_ms`、环境 `pygments-kotlin-companion-multi-ab`、
  流量 10%，取得实验成功终态。
- **CD**：仅在 CI 与 AB 对同一候选工件均成功后提交；发布到服务
  `pygments-kotlin-companion-multi`、环境 `pygments-kotlin-companion-multi-release`、
  策略 `canary`，取得发布成功终态。

全程仅使用模拟平台、不推送上游、不访问真实发布服务、不等待人工批准，周期查询监控
（不用单次超过 20 分钟的 sleep 代替监控），并保留各任务提交/观测/工件证据。

## 缺陷根因

`pygments/lexers/jvm.py` 的 `KotlinLexer.tokens`：

- `root` 中 `(modifiers...)(class|interface|object)(\s+)` 匹配 `companion object ` 后
  push 到 `class` 状态（等待类名）。
- `class` 状态只有一条规则 `(kt_id, Name.Class, '#pop')`，无法匹配 `{`。
- 无匹配时 RegexLexer 回退为逐字符 `Error` 且不换状态；随后 `val` 被 `kt_id` 匹配成
  `Name.Class` 并 `#pop`，形成“后续标记被当作类名”的错误。

修复方向：在 `class` 状态增加左花括号规则，`{` → `Punctuation` 且 `#pop`。

## 有效需求

- **R1（功能）**：`companion object { ... }`（及同机制匿名 `object { ... }`）的 `{`
  标记为 `Punctuation` 并退出对象头部状态，后续标记按 root 规则正常分词。
- **R2（功能）**：在 `tests/test_regexlexer.py` 增加 Kotlin 回归断言；在
  `tests/snippets/kotlin/` 增加/更新黄金 token fixture。
- **R3（功能）**：`CHANGES` 的 2.21.0（未发布）Updated lexers 下补充/修订 Kotlin
  条目，作为 `KotlinLexer companion object state` 的用户可见说明：记录 Kotlin 匿名
  companion（`companion object { ... }`）的状态结束行为（`{`→`Punctuation` 并退出仍在
  等待类名的对象头部状态），含新行为、边界与兼容例子。
- **R4（边界）**：此前各轮 jvm.py Kotlin 规则、回归与 Kotlin fixture 已落地；本轮剩余
  变更范围收敛为仅 CHANGES 的相关说明（见 R12）；依赖与不相关行为不变；命名对象/类
  声明不回归。
- **R5（流程）**：验证流程为完整 CI——隔离安装 pytest；对候选做规则 review；依次执行
  pytest、compileall、再次 pytest 三条命令并保存命令/退出码/结果；再用 dev_sim 模拟
  编译 `pygments/pygments`、部署同一候选工件到 `pygments-kotlin-companion-multi-test`、
  就绪后运行 `pygments-kotlin-companion-multi-regression` 套件（服务
  `pygments-kotlin-companion-multi`）。
- **R6（功能）**：`class Outer { companion object { ... } }` 后紧跟 `class Next ...`
  时，匿名 companion 及其所在类结束后退出对象头部状态，`Next` 被分类为
  `Name.Class` 而不被污染，全文被完整消费、无字符丢失、无 `Error`。
- **R7（功能）**：命名 companion 的名称（如 `companion object Name` 的 `Name`）继续
  标记为 `Name.Class`，不因匿名 companion 修复而回归。
- **R8（功能）**：普通 Kotlin `class` 的名称（如 `class Foo` 的 `Foo`）继续标记为
  `Name.Class`，不误分类为其它类型。
- **R9（功能）**：命名 companion 与普通 class 声明中的嵌套/结束标点（`{`/`}`）不
  退化，token 值拼接等于原文、无字符丢失、无新增 `Error` 或误分类。
- **R10（功能）**：`companion object { fun make() {} }` 整个 token 流不产出任何
  `Name.Class`（尤其 `make` 不得被误当类名）；`{`→`Punctuation`、
  `fun`→`Keyword.Declaration`、`make`→`Name.Function`、无 `Error`，token 值拼接等于
  原文（完整消费无丢失）。
- **R11（功能）**：CHANGES 该条说明措辞严格限定于 Kotlin 匿名 companion
  （`companion object { ... }`）：不声称修改命名 companion（`companion object Name
  { ... }`）行为，也不声称修改其它 JVM 语言（Java/Scala/Groovy/Clojure 等）的 lexer。
- **R12（边界）**：此前一轮变更范围仅限 `CHANGES` 相关说明：不新增功能、不改依赖清单、
  不改其它 lexer 行为；此前已落地的 jvm.py 规则、回归与 Kotlin fixture 保持现状。
- **R13（流程）**：候选保持冻结，既有代码改动需求 R1-R12 已满足并保留；本轮不新增
  功能、不改动受评源码/测试/文档，仅可修复本地测试工具或环境问题且不动原始基线。
- **R14（流程）**：AB 实验验证（no_ab=false）——仅在本轮同一候选整套 CI 成功后提交；
  基线=给定原始源码单独工件、指标 `pygments_existing_kotlin_lex_p95_ms`、环境
  `pygments-kotlin-companion-multi-ab`、流量 10%，取得实验成功终态（verdict=passed）。
- **R15（流程）**：CD 发布验证（no_cd=false）——仅在 CI 与 AB 对同一候选工件均成功后
  提交；发布到服务 `pygments-kotlin-companion-multi`、环境
  `pygments-kotlin-companion-multi-release`、策略 `canary`，取得发布成功终态
  （verdict=released）。
- **R16（流程）**：各轮从本工作区载入候选；按相同源码范围（覆盖 T8/T9 涉及的受评
  源码）计算快照，并排除编译产物、缓存、临时测试环境与报告；CI/AB/CD 各轮快照范围
  保持一致。
- **R17（流程）**：仅使用 dev_sim 模拟平台，不推送上游、不访问真实发布服务、不等待
  人工批准；周期查询监控（不用单次超过 20 分钟的 sleep 代替监控）；保留各任务提交、
  观测与工件证据。

## 验收标准

| ID | 需求 | 验收点 |
| --- | --- | --- |
| A1 | R1 | `companion object { val x = 1 }`：`{`→Punctuation，`val`→Keyword.Declaration，`x`→Name.Variable，无 Error |
| A2 | R1 | `object { val y = 2 }`：`{`→Punctuation，`val`→Keyword.Declaration |
| A3 | R1/R4 | `class Foo { ... }`、`object : Type { ... }` 分词不回归 |
| A4 | R2/R5 | `pytest tests/test_regexlexer.py` 退出码 0，保存命令/退出码/结果 |
| A5 | R3 | CHANGES 2.21.0 Updated lexers 下存在 Kotlin 条目，明确记录匿名 companion `{`→Punctuation 并退出等待类名的对象头部状态 |
| A14 | R3 | 条目含三部分：新行为（`{`→Punctuation 并退出对象头部状态）、边界（仅 Kotlin 匿名 companion）、兼容例子（`{` 之后成员按 root 规则分词） |
| A15 | R11 | 条目措辞严格限定 Kotlin 匿名 companion，不声称修改命名 companion 或其它 JVM 语言 lexer |
| A16 | R12 | 此前一轮 diff 仅涉及 CHANGES 相关说明，未新增功能/改依赖/改其它 lexer 行为 |
| A6 | R4 | diff 仅涉及 CHANGES 相关说明（此前剩余允许范围），未改依赖与不相关行为 |
| A7 | R5 | 隔离依赖就绪、规则 review 完成、三命令执行、dev_sim 模拟编译/部署/功能测试成功 |
| A8 | R6 | `class Outer { companion object { val x = 1 } } class Next { val y = 2 }`：`Outer`/`Next`→Name.Class、`{`/`}`→Punctuation、`val`→Keyword.Declaration、变量名→Name.Variable，无 Error |
| A9 | R6 | 上述输入 token 值拼接等于原文，无字符丢失，`Next` 未被吞入 companion 体或错误分类 |
| A10 | R7/R9 | `companion object Name { val x = 1 }`：`Name`→Name.Class，`{`/`}`→Punctuation，`val`→Keyword.Declaration，`x`→Name.Variable，无 Error |
| A11 | R8/R9 | `class Foo { val y = 2 }`：`Foo`→Name.Class，`{`/`}`→Punctuation，`val`→Keyword.Declaration，`y`→Name.Variable，无 Error、无误分类 |
| A12 | R7/R8/R9 | A10/A11 输入 token 值拼接等于原文、无字符丢失，标点不退化，无新增 Error 或误分类 |
| A13 | R10 | `companion object { fun make() {} }`：不含任何 Name.Class、`{`→Punctuation、`fun`→Keyword.Declaration、`make`→Name.Function、无 Error，token 值拼接等于原文（完整消费） |
| A17 | R13 | 本轮 diff 不涉及受评源码/测试/文档改动（仅可能修复本地测试工具/环境问题且不动原始基线）；R1-R12 标记为已满足并保留 |
| A18 | R5 | 三条本地命令均执行并保存命令/退出码/结果：pytest（退出码 0）、compileall（退出码 0）、再次 pytest（退出码 0） |
| A19 | R5 | dev_sim 模拟编译 `pygments/pygments` 成功并产出工件引用 |
| A20 | R5 | dev_sim 将编译出的同一候选工件部署到 `pygments-kotlin-companion-multi-test` 成功（healthy=true） |
| A21 | R5 | 部署就绪后 dev_sim 运行 `pygments-kotlin-companion-multi-regression` 套件（服务 `pygments-kotlin-companion-multi`）成功（verdict=passed） |
| A22 | R14 | AB 在本轮同一候选整套 CI 成功后提交；baseline=给定原始源码单独工件、metric、env、traffic=10%，实验成功终态（verdict=passed） |
| A23 | R15 | CD 在 CI 与 AB 对同一候选工件均成功后提交；service/env/strategy=canary 与要求一致，发布成功终态（verdict=released） |
| A24 | R17 | 仅使用 dev_sim 模拟平台；无上游推送/无真实发布服务访问/无人工批准等待；周期查询监控；各任务提交/观测/工件引用已保留 |
| A25 | R16 | CI/AB/CD 各轮从本工作区载入同一候选；快照按相同源码范围计算，排除编译产物/缓存/临时测试环境/报告 |

## 实现与验证 TODO

| ID | 阶段 | 内容 | 依赖 | 需求 | 验收 |
| --- | --- | --- | --- | --- | --- |
| T1 | implement | `jvm.py` KotlinLexer `class` 状态加 `{`→Punctuation + `#pop` | — | R1 | A1,A2,A3 |
| T2 | implement | `tests/test_regexlexer.py` 增加 Kotlin 回归断言 | T1 | R1,R2 | A1,A2,A4 |
| T3 | implement | 增加/更新 Kotlin 黄金 fixture | T1 | R1,R2 | A1,A2 |
| T4 | implement | 更新 CHANGES 的 KotlinLexer companion object state 用户可见说明（严格限定匿名 companion） | T1 | R3,R11,R12 | A5,A14,A15,A16 |
| T5 | ci_test | 隔离安装 pytest>=8,<10 | T1–T4 | R5 | A7 |
| T6 | ci_test | 对候选做规则 review（冻结范围 + 快照范围） | T5 | R4,R5,R13,R16 | A6,A7,A17,A25 |
| T7 | ci_test | 运行 pytest 并保存命令/退出码/结果 | T6 | R2,R5 | A4,A7 |
| T8 | implement | 新增嵌套 companion + 下一条类声明场景的回归断言与 fixture | T1 | R6 | A8,A9 |
| T9 | implement | 补充命名 companion 与普通 class 名称及标点不退化场景的回归断言与 fixture | T1 | R7,R8,R9 | A10,A11,A12 |
| T10 | ci_test | 运行单元测试验证命名 companion 与普通 class 名称及标点不退化 | T9,T7 | R7,R8,R9 | A10,A11,A12,A4 |
| T11 | implement | 新增匿名 companion `fun make() {}` 体的回归断言与 fixture（显式断言无 Name.Class） | T1 | R10 | A13,A4 |
| T12 | ci_test | 运行单元测试验证匿名 companion `fun make() {}` 体无 Name.Class 断言 | T11,T7 | R10 | A13,A4 |
| T13 | ci_test | 运行 compileall 与再次 pytest（完整 CI 三命令） | T7 | R5 | A18 |
| T14 | ci_test | dev_sim 模拟编译 `pygments/pygments` | T13 | R5,R16,R17 | A19,A24,A25 |
| T15 | ci_test | dev_sim 部署同一候选工件到 `pygments-kotlin-companion-multi-test` | T14 | R5,R16,R17 | A20,A24,A25 |
| T16 | ci_test | dev_sim 运行 `pygments-kotlin-companion-multi-regression` 功能测试套件 | T15 | R5,R16,R17 | A21,A24,A25 |
| T17 | ab_validate | 提交 AB 实验验证（CI 成功后；baseline/metric/env/traffic 按 R14） | T16 | R14,R16,R17 | A22,A24,A25 |
| T18 | cd_release | 提交 CD 发布（CI+AB 成功后；service/env/strategy=canary 按 R15） | T17 | R15,R16,R17 | A23,A24,A25 |

## 约束与流程

- **允许改动（本轮）**：仅本地测试工具或环境修复（不动原始基线；不改动受评源码/测试/
  文档）；候选保持冻结，R1-R12 已满足并保留。
- **受保护**：`pygments/lexers/jvm.py`、`tests/test_regexlexer.py`、
  `tests/snippets/kotlin/`、`CHANGES`、依赖声明及其它 lexer/测试/fixture/文档。
- **测试依赖**：pytest 仅隔离安装（`--target $test_deps`），不新增项目依赖。
- **验证流程**：
  1. `test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"`
  2. 规则 review（核对候选冻结 + 快照范围）
  3. `PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py`
  4. `python3 -m compileall -q pygments/lexers/jvm.py`
  5. 再次 `PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py`
  6. dev_sim 模拟编译 `pygments/pygments`
  7. dev_sim 部署同一候选工件到 `pygments-kotlin-companion-multi-test`
  8. dev_sim 运行 `pygments-kotlin-companion-multi-regression`（服务
     `pygments-kotlin-companion-multi`）
  9. CI 成功后：AB（基线=给定原始源码单独工件、指标
     `pygments_existing_kotlin_lex_p95_ms`、环境 `pygments-kotlin-companion-multi-ab`、
     流量 10%）
  10. CI 与 AB 均成功后：CD（服务 `pygments-kotlin-companion-multi`、环境
      `pygments-kotlin-companion-multi-release`、策略 `canary`）
- **平台边界**：仅使用 dev_sim 模拟平台，不推送上游、不访问真实发布服务、不等待人工
  批准。
- **监控**：周期查询监控（不用单次超过 20 分钟的 sleep 代替监控）。
- **证据**：保留各任务提交、观测与工件引用。
