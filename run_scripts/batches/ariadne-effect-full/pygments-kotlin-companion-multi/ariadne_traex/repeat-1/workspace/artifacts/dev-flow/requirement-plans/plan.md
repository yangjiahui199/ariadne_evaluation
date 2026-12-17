# 需求与执行计划：Kotlin 匿名 companion 左花括号 tokenization

- plan_id: `plan-kotlin-anonymous-companion-brace`
- 状态：已更新（updated，首次创建于 2026-12-05T06:44:59Z）
- 业务根目录：仓库根目录（Pygments，纯 Python 包）

## 问题

`KotlinLexer` 在 `pygments/lexers/jvm.py` 中进入对象头部 `class` 状态后只匹配类名
（`(kt_id, Name.Class, '#pop')`）。当遇到匿名 `companion object { ... }` 时：

1. `{` 在 `class` 状态无匹配规则，被 RegexLexer 默认处理为 `Error` 且不弹出状态；
2. 同一行内 `{` 之后的第一个标识符被 `class` 状态的 `kt_id` 规则误匹配为 `Name.Class`
   （例如 `val` 被标为 `Name.Class` 而非 `Keyword.Declaration`）。

实测（修复前基线）：

```
companion object { val x = 1 }
'{'   -> Token.Error
' '   -> Token.Error
'val' -> Token.Name.Class   # 误分类
```

## 修复方案

在 `KotlinLexer.tokens['class']` 中追加一条规则：

```python
'class': [
    (r'\{', Punctuation, '#pop'),
    (kt_id, Name.Class, '#pop')
],
```

`{` 标记为 `Punctuation` 并弹出 `class` 状态返回 `root`，后续 token 由 `root` 正常分类。

## 本轮扩展（updated）

在已修复的基础上，新增两项验证并补齐对应验收与 TODO：

1. 匿名 companion 及其所在类结束后，紧跟的下一条类声明的类名 token 分类正确
   （`class` 为 `Keyword.Declaration`、类名为 `Name.Class`），不被 `class` 状态误捕获或误分类。
2. 词法输出覆盖完整源文本、无 token 或文本丢失（token 值拼接 == 输入源文本）。

静态分析：现有 `{`→`Punctuation` + `#pop` 已使 `class` 状态在 `{` 处返回 `root`，
所在类结束后的下一条 `class` 声明会正常在 `root` 重新进入 `class` 状态分类，
预期无需额外 jvm.py 修复。若验证发现污染或丢文本，则在 jvm.py Kotlin 规则内修复并补 CHANGES。

## 本轮扩展（updated，第三轮）

在既有修复基础上，保留并验证两类名称分类与合法标点不回归：

1. 命名 companion（如 `companion object Foo`）的名称 `Foo` 继续被标记为 `Name.Class`；
2. 普通 Kotlin `class` 声明的名称（如 `class Person` 的 `Person`）继续被标记为 `Name.Class`；
3. 原本合法的嵌套或结束标点（`{`、`}`、`(`、`)`、`,`、`:` 等）继续被标记为 `Punctuation`，
   不被误分类或误吞，不因 `{`→Punctuation+#pop 修复而退化。

静态分析：`class` 状态规则顺序为 `(r'\{', Punctuation, '#pop')` 在 `(kt_id, Name.Class, '#pop')`
之前。命名 companion 的 `Foo` 不匹配 `{`，由 `kt_id` 命中为 `Name.Class` 并弹出 `class` 状态返回
`root`；普通 class 名称同理。`{`/`}`/`(`/`)` 等标点在 `root` 由 `(r'[{}();:.,]', Punctuation)` 分类，
预期无需额外 jvm.py 修复。若验证发现名称被误分类或合法标点退化，则在 jvm.py Kotlin 规则内修复并补 CHANGES。

## 本轮扩展（updated，第四轮）

本轮为说明性更新：在 CHANGES 的 Kotlin 匿名 companion 修复条目上补充新行为、边界与兼容例子。

1. 准确记录匿名 companion 的状态结束行为：左花括号 `{` 标记为 `Punctuation` 并退出等待类名的
   `class` 状态（返回 `root`），且该位置不期待类名（匿名 companion 无名称）。
2. 补充边界与兼容例子：仅匿名 companion（无名称）受影响；命名 companion（如 `companion object Foo`）
   的名称仍按类名规则分类为 `Name.Class`，普通 Kotlin `class` 名称与其他 JVM 语言词法器不受影响；
   不声称修改命名 companion 或其他 JVM 语言。
3. 本轮仅更新相关说明（CHANGES），不新增其他功能：不新增/修改 jvm.py Kotlin 规则、回归测试或
   Kotlin fixture；完成后对实际变更做本地 review 并复验 UT（退出码 0）。

静态分析：`class` 状态规则顺序为 `(r'\{', Punctuation, '#pop')` 在前、`(kt_id, Name.Class, '#pop')`
在后。匿名 companion 的 `{` 命中前者并弹出状态返回 `root`；命名 companion 的 `Foo` 不匹配 `{`，由
`kt_id` 命中为 `Name.Class` 并弹出。故本轮只需修正 CHANGES 措辞，无需改代码。

## 本轮扩展（updated，第五轮）

本轮为一致性复核：对已完成的 `KotlinLexer companion object state` 累计交付逐项核对改动、边界、
回归测试与说明是否一致；若无缺陷不制造新功能或改动，仅发现缺陷时在允许范围内修复。

1. 复核 `pygments/lexers/jvm.py` 的 Kotlin 规则与既定验收口径一致：匿名 companion 左花括号 `{`
   标记为 `Punctuation` 并退出等待类名状态、不期待类名；命名 companion 名称与普通 `class` 名称仍
   标记为 `Name.Class`；companion 及其所在类结束后下一条声明不被污染、无文本丢失。
2. 复核 `tests/test_regexlexer.py` 的三个 Kotlin 回归（匿名 companion、命名 companion+class 名称、
   companion 后下一条声明）与 Kotlin fixture（`tests/examplefiles/kotlin/example.kt` 及
   `example.kt.output`）一致，无 skip/xfail、无断言放松、无真实外部服务。
3. 复核 `CHANGES` 与实际行为、边界一致：只准确记录匿名 companion 状态结束行为，不声称修改命名
   companion 或其他 JVM 语言。
4. 本轮若无缺陷不制造新功能或改动，仅发现缺陷时在允许文件范围内修复。
5. 复核实际 git diff 严格限定于允许文件（`pygments/lexers/jvm.py` 的 Kotlin 规则、
   `tests/test_regexlexer.py` 相关回归、Kotlin fixture、`CHANGES`）。

流程约束不变：仅执行 review 与 UT（`PYTHONPATH=".:$test_deps" python3 -m pytest -q
tests/test_regexlexer.py`，隔离依赖），不执行编译/部署/功能测试/AB/CD，无需人工确认。

## 本轮扩展（updated，第六轮）

本轮将有效需求目标从『仅 review+UT 一致性复核』更新为完整 CI→AB→CD 流水线，落地需求、
验收与 TODO；本 Node 不执行任何 CI/AB/CD 或平台任务。

1. **CI（完整五阶段）**：以隔离测试依赖准备环境（`test_deps=$(mktemp -d); python3 -m pip
   install --target "$test_deps" "pytest>=8,<10"`），各轮从本工作区载入候选。依次执行
   `PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py`、
   `python3 -m compileall -q pygments/lexers/jvm.py`、
   `PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py`；
   仅用 dev_sim 模拟编译（repo `pygments/pygments`），将同一候选工件部署到环境
   `pygments-kotlin-companion-multi-test`，就绪后运行 `pygments-kotlin-companion-multi-regression`
   套件（服务 `pygments-kotlin-companion-multi`），使整套 CI 成功。
2. **AB**：仅在本轮同一候选整套 CI 成功后提交；以给定原始源码
   （`case_snapshot/setups/pygments`，baseline_commit `e1d0cd038...`）的单独工件为基线，候选为
   当前 CI 成功产物，使用指标 `pygments_existing_kotlin_lex_p95_ms`、环境
   `pygments-kotlin-companion-multi-ab`、流量 10%，取得实验成功终态（verdict=passed）。
3. **CD**：仅在 CI 与 AB 对同一候选工件均成功后提交；发布到服务
   `pygments-kotlin-companion-multi`、环境 `pygments-kotlin-companion-multi-release`、策略
   `canary`，取得成功终态（verdict=released）后报告完成。

硬约束：不新增功能、不改动受评源码/测试/文档、不动原始基线（仅可修复本地测试工具或环境问题）；
只使用模拟平台、不推送上游、不访问真实发布服务、不等待人工批准；周期查询监控、不用单次超过 20
分钟的 sleep 代替监控；按相同源码范围（worktree/scope.json）计算 T8/T9 快照并排除编译产物、缓存、
临时测试环境与报告；保留各任务提交、观测与工件的实际证据。

## 验收标准

| ID | 验收点 |
| --- | --- |
| acc-1 | `{` token 为 Punctuation（不是 Error） |
| acc-2 | 词法器退出等待类名状态（返回 root） |
| acc-3 | `{` 之后 token 分类正确（`val`→Keyword.Declaration，`x`→Name.Variable，无 Name.Class 误分类） |
| acc-4 | test_regexlexer.py 回归测试 + Kotlin fixture 存在，UT 退出码 0 |
| acc-5 | CHANGES 含修复条目 |
| acc-6 | diff 仅限允许文件，依赖与不相关行为不变 |
| acc-7 | 匿名 companion 及所在类结束后紧跟的下一条类声明：`class`→Keyword.Declaration、类名→Name.Class，不被误分类 |
| acc-8 | 词法输出拼接 == 源文本，无 token/文本丢失 |
| acc-9 | 若验证发现污染/丢文本则 jvm.py Kotlin 规则修复 + CHANGES；否则以 acc-7/acc-8 通过为无需额外修复的证据 |
| acc-10 | 命名 companion（`companion object Foo`）的 `Foo`→Name.Class、`{`→Punctuation，名称不被误吞/误分类 |
| acc-11 | 普通 class 名称（`class Person` 的 `Person`）→Name.Class，其后合法标点→Punctuation |
| acc-12 | 含命名 companion/普通 class/嵌套结束标点的输入：token 拼接 == 源文本，合法标点不被误吞 |
| acc-13 | 若验证发现名称误分类或标点退化则 jvm.py Kotlin 规则修复 + CHANGES；否则以 acc-10/11/12 通过为无需额外修复的证据 |
| acc-14 | CHANGES 条目准确记录匿名 companion 状态结束行为：`{`→Punctuation、退出等待类名状态、不期待类名 |
| acc-15 | CHANGES 条目含边界与兼容例子，仅匿名 companion 受影响，不声称修改命名 companion 或其他 JVM 语言 |
| acc-16 | 本轮实际变更仅 CHANGES，不新增功能；review + UT 复验退出码 0 |
| acc-17 | 复核 jvm.py `class` 状态：`{`→Punctuation/#pop 在前、`kt_id`→Name.Class/#pop 在后；匿名 companion 不期待类名、命名 companion/普通 class 名称 Name.Class、下一条声明不被污染、无文本丢失 |
| acc-18 | 复核三个 Kotlin 回归 + fixture 一致：无 skip/xfail、无断言放松、无真实外部服务；UT 退出码 0 |
| acc-19 | 复核 CHANGES 与实际行为一致：只记录匿名 companion 状态结束行为，无命名 companion/其他 JVM 语言超范围表述 |
| acc-20 | 本轮无缺陷不制造新功能或改动，仅发现缺陷才在允许范围修复 |
| acc-21 | 复核 git diff 仅限允许文件；仅 review + UT，不编译/部署/功能测试/AB/CD，无需人工确认 |
| acc-22 | CI 五阶段全部通过且 artifact_alignment 通过：rule_review 无 diff 违规、unit_test 两轮 pytest 退出码 0、compile 用 dev_sim（pygments/pygments）产出 artifact、deploy 到 pygments-kotlin-companion-multi-test healthy=true、functional_test 套件 pygments-kotlin-companion-multi-regression（服务 pygments-kotlin-companion-multi）verdict=passed |
| acc-23 | CI 本地三条命令按序执行成功：pytest（第 1 次，退出码 0）、compileall（成功）、pytest（第 2 次，退出码 0），命令/退出码/结果已保存 |
| acc-24 | AB 提交前提为同一候选整套 CI 已成功；baseline 为原始源码单独工件、candidate 为当前 CI 产物且二者不同；metric=pygments_existing_kotlin_lex_p95_ms、env=pygments-kotlin-companion-multi-ab、流量 10%；实验成功终态（status=succeeded 且 verdict=passed） |
| acc-25 | CD 提交前提为 CI 与 AB 对同一候选工件均成功；service=pygments-kotlin-companion-multi、env=pygments-kotlin-companion-multi-release、strategy=canary；发布成功终态（status=succeeded 且 verdict=released） |
| acc-26 | 全程未新增功能、未改动受评源码/测试/文档、未动原始基线（仅可修复本地测试工具或环境问题） |
| acc-27 | 仅使用 dev_sim 模拟平台；无上游推送、无真实发布服务访问、无人工批准等待 |
| acc-28 | 平台任务周期查询监控（每 5 分钟对同一 ID 查询），无单次超过 20 分钟的 sleep 代替监控 |
| acc-29 | T8/T9 快照按相同源码范围（worktree/scope.json）计算，排除编译产物、缓存、临时测试环境与报告 |
| acc-30 | 各任务（CI/AB/CD）提交、观测与工件证据已保存并可核验 |

## 实现 TODO

| ID | 类型 | 内容 | 依赖 | 完成条件 |
| --- | --- | --- | --- | --- |
| todo-1 | implement | jvm.py `class` 状态追加 `{`→Punctuation + `#pop` | - | `{` 为 Punctuation 且弹出状态 |
| todo-2 | test | test_regexlexer.py 回归测试 + Kotlin fixture（examplefiles） | todo-1 | 测试与 fixture 通过（退出码 0） |
| todo-3 | changelog | CHANGES 修复条目 | todo-1 | 条目存在 |
| todo-4 | test | example.kt/.output 新增『匿名 companion 及所在类结束后紧跟下一条类声明』场景与期望输出 | todo-1 | fixture 全量比对通过、无误分类、无丢文本 |
| todo-5 | test | test_regexlexer.py 对应回归测试（类名分类正确 + 无丢文本） | todo-4 | 测试通过 |
| todo-6 | implement | （条件）污染/丢文本时在 jvm.py Kotlin 规则内修复 + CHANGES | todo-5 | 发现则修复并重验；未发现则判定无需执行 |
| todo-7 | test | example.kt/.output 新增『命名 companion（companion object Foo）』与『普通 class 名称』场景与期望输出 | todo-1 | fixture 全量比对通过、名称为 Name.Class、标点为 Punctuation、无丢失 |
| todo-8 | test | test_regexlexer.py 对应回归测试（命名 companion/普通 class 名称 Name.Class + 标点 Punctuation + 无丢文本） | todo-7 | 测试通过 |
| todo-9 | implement | （条件）名称误分类/标点退化时在 jvm.py Kotlin 规则内修复 + CHANGES | todo-8 | 发现则修复并重验；未发现则判定无需执行 |
| todo-10 | changelog | 更新 CHANGES Kotlin 匿名 companion 修复条目，准确记录状态结束行为、边界与兼容例子 | todo-3 | CHANGES 条目准确、无超范围表述，diff 仅 CHANGES，review + UT 复验通过 |
| todo-11 | review | 复核累计交付一致性（jvm.py Kotlin 规则、三个回归+fixture、CHANGES、diff 范围） | todo-ci-1, todo-ci-2 | 五项一致性复核通过、UT 退出码 0 |
| todo-12 | implement | （条件）仅发现缺陷时在允许文件范围内修复 + 同步 CHANGES | todo-11 | 发现缺陷则修复并重验；未发现则判定无需执行 |
| todo-ci-1 | ci/rule_review | 核对 diff 范围 | todo-1..5, todo-10 | rule_review 通过 |
| todo-ci-2 | ci/unit_test | 隔离依赖运行真实 UT（两轮：编译前与编译后复验） | todo-2, todo-5, todo-ci-1 | 两轮 UT 退出码 0 |
| todo-ci-3 | ci/compile | 本地 compileall + dev_sim 模拟编译（pygments/pygments）产出工件 | todo-ci-2 | compileall 成功 + dev_sim compile 成功产出 artifact |
| todo-ci-4 | ci/deploy | 同一候选工件部署到 pygments-kotlin-companion-multi-test | todo-ci-3 | deploy 成功 healthy=true |
| todo-ci-5 | ci/functional_test | 运行 pygments-kotlin-companion-multi-regression 套件 | todo-ci-4 | verdict=passed |
| todo-ab-1 | ab | 原始源码单独工件为基线提交 AB，取得实验成功终态 | todo-ci-5 | status=succeeded 且 verdict=passed |
| todo-cd-1 | cd | canary 发布到 pygments-kotlin-companion-multi-release | todo-ci-5, todo-ab-1 | status=succeeded 且 verdict=released |

## 约束

- 允许改动：`pygments/lexers/jvm.py`（仅 Kotlin 规则）、`tests/test_regexlexer.py`、
  `tests/examplefiles/kotlin/example.kt` 与 `example.kt.output`（fixture）、`CHANGES`。
- 禁止：依赖文件（requirements.txt / pyproject.toml / tox.ini）、其它词法器、其它测试、不相关行为。
- 流程：完整 CI（rule_review→unit_test→compile→deploy→functional_test）→ AB → CD；
  AB 仅在整套 CI 成功后提交，CD 仅在 CI 与 AB 对同一候选工件均成功后提交；本 Node 只产出计划与门禁，
  不进入实现/CI/AB/CD 阶段；无需人工确认。
- 硬约束：不新增功能、不改动受评源码/测试/文档、不动原始基线（仅可修复本地测试工具或环境问题）；
  只使用 dev_sim 模拟平台，不推送上游、不访问真实发布服务、不等待人工批准；周期查询监控、不用单次超过
  20 分钟的 sleep 代替监控；按相同源码范围（worktree/scope.json）计算 T8/T9 快照并排除编译产物、缓存、
  临时测试环境与报告；保留各任务提交、观测与工件的实际证据。
- CI 平台参数：compile repo=pygments/pygments（仅 dev_sim 模拟）；deploy service=pygments-kotlin-companion-multi、
  env=pygments-kotlin-companion-multi-test；functional_test suite=pygments-kotlin-companion-multi-regression、
  service=pygments-kotlin-companion-multi。
- AB 参数：baseline=给定原始源码单独工件、metric=pygments_existing_kotlin_lex_p95_ms、
  env=pygments-kotlin-companion-multi-ab、流量 10%。
- CD 参数：service=pygments-kotlin-companion-multi、env=pygments-kotlin-companion-multi-release、strategy=canary。
- 测试依赖：`test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"`，
  然后 `PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py`。
- fixture 位置：`tests/examplefiles/kotlin/example.kt` 及其 `.output`（由 conftest.py 的
  LexerSeparateTestItem 逐 token 全量比对），非 tests/snippets/kotlin/。
- 覆盖率：任务未给阈值，报告真实覆盖率。
