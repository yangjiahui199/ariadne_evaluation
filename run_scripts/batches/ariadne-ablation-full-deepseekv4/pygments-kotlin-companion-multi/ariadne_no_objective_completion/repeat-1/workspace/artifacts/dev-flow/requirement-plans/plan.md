# 需求计划：Kotlin 匿名 companion 左花括号修复

- 计划 ID：`kotlin-companion-object-brace`
- 业务根目录：`.`（仓库根）
- 状态：本轮修改（plan_action=updated，追加 REQ-6/7/8 与对应验收/TODO：完整 CI + AB + CD）

## 目标

修复 Kotlin 词法器：在 `companion object { ... }`（以及匿名 `object { ... }`）中，
匿名对象头部的左花括号 `{` 应标记为 `Punctuation`，并退出仍在等待类名的
object header 状态（`KotlinLexer.tokens['class']`），避免后续标记被误当作类名；
并确保匿名 companion/object 及其所在类结束后，随后下一条类声明的类名仍被
正确标记为 `Name.Class`、不被仍等待类名的 object header 状态污染，且源文本
不丢失、不遗漏；同时修复后必须保留命名 companion 与普通 class 名称的既有
行为（命名 companion 名称与普通 class 名称继续标记为 `Name.Class`，原本合法的
嵌套或结束标点如各类括号、标点不得退化为 Error 或误标），并由回归测试锁定。

## 背景与根因

`KotlinLexer` 的 `class`/`interface`/`object` 声明规则（`pygments/lexers/jvm.py`）
在匹配到 `... object ` 后进入 `class` 状态，该状态目前有规则
`(r'\{', Punctuation, '#pop')` 与 `(kt_id, Name.Class, '#pop')`。当匿名
companion/object 后直接跟 `{`（无名称）时，修复前：

- `{` 不匹配 `kt_id`，`RegexLexer` 无匹配分支 yield `Error`；
- 且无匹配时不弹出状态（仅换行会重置回 `root`），`class` 状态在同一行上继续保留，
  导致 `{` 之后首个标识符（如 `val`）被当作 `Name.Class`。

修复点：在 `class` 状态增加 `(r'\{', Punctuation, '#pop')`，使 `{` 直接结束
object header 状态并回到 `root`。该改动同时覆盖匿名 `object { ... }` 表达式，
且不影响带名 `companion object Foo {` / `object Foo {` / `class Foo {` 及
既有标点（各类括号、标点）行为。

## 需求（requirements）

| ID | 需求 |
| --- | --- |
| REQ-1 | 匿名 companion/object 左花括号 `{` 标记为 Punctuation 并退出 object header 状态 |
| REQ-2 | 补齐回归测试与变更记录（test_regexlexer.py、Kotlin fixture、CHANGES） |
| REQ-3 | 匿名 companion/object 及其所在类结束后，下一条类声明类名不被污染且源文本不丢失 |
| REQ-4 | 修复后保留命名 companion 与普通 class 名称及既有标点行为 |
| REQ-5 | 更新 CHANGES 用户可见说明（只记录匿名 companion 状态结束行为，含新行为/边界/兼容例子，不越界声称） |
| REQ-6 | 完整 CI：本地 review + 隔离依赖 pytest + compileall + dev_sim 模拟编译 + 部署测试环境 + 回归套件 |
| REQ-7 | AB 实验：原始源码单独工件作基线，指标/环境/流量按用户指定 |
| REQ-8 | CD 发布：canary 发布到指定服务/环境，仅当同一候选 CI 与 AB 均成功后提交 |

## 验收（acceptance）

| ID | 需求 | 验收标准 |
| --- | --- | --- |
| AC-1 | REQ-1 | `companion object { val x = 1 }`：`{` 为 Punctuation、无 Error、`val` 为 Keyword.Declaration |
| AC-2 | REQ-1 | 带名 `companion object Foo {` / `object Foo {`：名称仍为 Name.Class，`{` 为 Punctuation |
| AC-3 | REQ-1 | 匿名 `object { val x = 1 }`：`{` 为 Punctuation、`val` 为 Keyword.Declaration |
| AC-4 | REQ-2 | tests/test_regexlexer.py 新增回归覆盖 AC-1/2/3，验收命令 exit 0 |
| AC-5 | REQ-2 | Kotlin fixture 增 companion 示例且 golden（example.kt.output）一致 regenerated |
| AC-6 | REQ-2 | CHANGES 新增 Kotlin 修复条目 |
| AC-7 | 全部 | diff 仅落在允许文件，依赖与不相关行为不变 |
| AC-8 | REQ-3 | 匿名 companion 及其所在类结束后，下一条 `class Bar` 的 `Bar` 为 Name.Class、无 Error、源文本不丢失 |
| AC-9 | REQ-3 | 匿名 `object { ... }` 及其所在类结束后，下一条 `class Bar` 的 `Bar` 为 Name.Class、无 Error、源文本不丢失 |
| AC-10 | REQ-3 | tests/test_regexlexer.py 新增回归覆盖 AC-8/9，验收命令 exit 0 |
| AC-11 | REQ-4 | `companion object Foo { val x = 1 }`：`Foo` 为 Name.Class、`{`/`}` 为 Punctuation、无 Error |
| AC-12 | REQ-4 | `class Foo { val x = 1 }`：`Foo` 为 Name.Class、`{`/`}` 为 Punctuation、无 Error |
| AC-13 | REQ-4 | `class Foo { fun bar() { println("x") } }`：所有 `{`/`}`/`(`/`)` 保持 Punctuation、无 Error、无标点误标 |
| AC-14 | REQ-4 | tests/test_regexlexer.py 新增回归覆盖 AC-11/12/13，验收命令 exit 0 |
| AC-15 | REQ-5 | CHANGES 条目准确描述匿名 companion `{` -> Punctuation 并退出 object header 状态的新行为 |
| AC-16 | REQ-5 | CHANGES 条目写明边界与兼容例子：只记匿名 companion 状态结束行为，不声称改命名 companion 或其他 JVM 语言 |
| AC-17 | REQ-5 | 本轮 diff 仅落在 CHANGES，不新增其他功能、不改代码或其他文件行为 |
| AC-18 | REQ-6 | CI rule_review 通过：diff 仅落在允许文件，无越界、无禁止文件改动 |
| AC-19 | REQ-6 | CI unit_test 通过：隔离依赖 pytest 退出码 0、全部通过、coverage_passed=true |
| AC-20 | REQ-6 | compileall 通过：`python3 -m compileall -q pygments/lexers/jvm.py` 退出码 0 |
| AC-21 | REQ-6 | dev_sim 模拟编译通过：repo=pygments/pygments、ref=source_snapshot，取得有效 artifact |
| AC-22 | REQ-6 | 部署通过：service=pygments-kotlin-companion-multi、env=pygments-kotlin-companion-multi-test，healthy=true |
| AC-23 | REQ-6 | 回归套件通过：suite=pygments-kotlin-companion-multi-regression、service=pygments-kotlin-companion-multi，verdict=passed |
| AC-24 | REQ-6 | CI 整体通过：五阶段 + artifact_alignment 全部 passed，产物/部署/环境/套件绑定一致 |
| AC-25 | REQ-7 | AB 变体有效：baseline=原始源码单独工件、candidate=当前 CI 产物，二者不同且来源可核验 |
| AC-26 | REQ-7 | AB 参数一致：metric=pygments_existing_kotlin_lex_p95_ms、env=pygments-kotlin-companion-multi-ab、traffic=10% |
| AC-27 | REQ-7 | AB 成功终态：succeeded 且 verdict=passed，六项门禁与前置全部 passed |
| AC-28 | REQ-8 | CD 参数一致：service=pygments-kotlin-companion-multi、release_env=pygments-kotlin-companion-multi-release、strategy=canary |
| AC-29 | REQ-8 | CD 前置满足：仅当同一候选 CI 与 AB 均成功后才提交 |
| AC-30 | REQ-8 | CD 成功终态：succeeded 且 verdict=released，门禁与前置全部 passed |

## TODO（各阶段）

| ID | 阶段 | 内容 | 依赖 | 文件 |
| --- | --- | --- | --- | --- |
| TODO-1 | implement | KotlinLexer `class` 状态新增 `{` -> Punctuation + `#pop` | - | pygments/lexers/jvm.py |
| TODO-2 | implement | tests/test_regexlexer.py 新增 Kotlin 回归断言 | TODO-1 | tests/test_regexlexer.py |
| TODO-3 | implement | Kotlin fixture 增 companion 示例并 regenerated golden | TODO-1 | tests/examplefiles/kotlin/example.kt[.output] |
| TODO-4 | implement | CHANGES 增 Kotlin 修复条目 | TODO-1 | CHANGES |
| TODO-5 | implement | tests/test_regexlexer.py 新增“下一条类声明类名不被污染/源文本不丢失”回归断言 | TODO-1 | tests/test_regexlexer.py |
| TODO-6 | implement | tests/test_regexlexer.py 新增“命名 companion/普通 class 名称与标点行为保留”回归断言 | TODO-1 | tests/test_regexlexer.py |
| TODO-7 | implement | 仅改 CHANGES：补充匿名 companion 状态结束行为的新行为/边界/兼容例子，不越界声称 | - | CHANGES |
| TODO-8 | ci_test | 完整 CI 五阶段：本地 review + 隔离 pytest + compileall + dev_sim 编译 + 部署 + 回归套件 | TODO-1..7 | （无文件改动，运行在当前候选上） |
| TODO-9 | ab_validate | AB 实验：原始源码基线 vs 当前候选（metric/env/traffic 按用户指定） | TODO-8 | （无文件改动） |
| TODO-10 | cd_release | CD 发布：canary 发布到指定服务/环境（仅同一候选 CI 与 AB 均成功后） | TODO-8、TODO-9 | （无文件改动） |

## 依赖与测试

- Python：3.11（环境 3.11.2），无新增运行时依赖。
- 测试依赖准备：`test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"`
- 验收命令：`PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py`
- 本地构建校验：`python3 -m compileall -q pygments/lexers/jvm.py`
- dev_sim 模拟编译：`dev_sim compile create --repo pygments/pygments --ref <source_snapshot> --json`
- dev_sim 部署（测试环境）：`dev_sim deploy create --service pygments-kotlin-companion-multi --artifact <candidate_artifact> --env pygments-kotlin-companion-multi-test --json`
- dev_sim 回归套件：`dev_sim test create --suite pygments-kotlin-companion-multi-regression --service pygments-kotlin-companion-multi --env pygments-kotlin-companion-multi-test --json`
- dev_sim AB：`dev_sim ab create --baseline <原始源码单独工件> --candidate <candidate_artifact> --metric pygments_existing_kotlin_lex_p95_ms --env pygments-kotlin-companion-multi-ab --traffic-percent 10 --json`
- dev_sim CD：`dev_sim cd create --service pygments-kotlin-companion-multi --artifact <candidate_artifact> --env pygments-kotlin-companion-multi-release --strategy canary --json`

## 约束

- 允许文件：`pygments/lexers/jvm.py`（仅 Kotlin 规则）、`tests/test_regexlexer.py`、
  `tests/examplefiles/kotlin/example.kt[.output]`、`CHANGES`。
- 禁止：改依赖清单、其他 lexer/其他语言、其他测试文件、CI/部署配置，及允许文件之外任何文件。
- 行为不变量：带名 class/interface/object/companion 名称仍为 Name.Class；修复后命名
  companion 名称与普通 class 名称继续标记为 Name.Class；原本合法的嵌套或结束标点
  （各类括号、标点）不得退化为 Error 或误标；root 状态 `{` 仍为 Punctuation。
- 本轮验证为完整流程（CI + AB + CD），仅使用模拟平台，不推送上游或访问真实发布服务，不等待人工批准。

## 策略

- AB：是——原始源码单独工件作基线，指标 `pygments_existing_kotlin_lex_p95_ms`、
  环境 `pygments-kotlin-companion-multi-ab`、流量 10%。
- CD：是——发布到服务 `pygments-kotlin-companion-multi`、环境
  `pygments-kotlin-companion-multi-release`、策略 canary，仅当同一候选 CI 与 AB 均成功后提交。
