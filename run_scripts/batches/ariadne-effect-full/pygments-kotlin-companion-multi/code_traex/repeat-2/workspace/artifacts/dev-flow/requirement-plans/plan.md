# 需求计划：Kotlin 词法器匿名 companion object 头部状态修复

- 计划 ID：`kotlin-anonymous-companion-object-state-fix`
- 动作：`updated`（本轮「在审核过的最新候选上完成 CI、AB、CD」：对上一轮已 review 的最新候选执行完整 CI、AB、CD，不新增功能或改动受评源码/测试/文档，可修复本地测试工具或环境问题，不动原始基线）
- 项目根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/pygments-kotlin-companion-multi/code_traex/repeat-2/workspace`
- 业务根目录：`pygments`（`pygments/lexers/jvm.py`）

## 背景

Kotlin 词法器进入对象/类头部状态（`class` 状态）后一直期待一个类名；匿名 companion 的 `{` 应结束这个状态，否则后续标记会被当作类名。

首轮任务从「仅记录背景、不改代码」升级为实际修复：支持 `companion object { ... }`，`{` 为 Punctuation，退出仍在等待类名的状态；并且只用 review 与 UT 验证。

第三轮要求验证「后续样式与下一条声明」（REQ-4）：匿名 companion 与所在类结束后，下一条类声明的类名标记不被污染、源文本不丢失。第四轮任务要求「保留命名 companion 的已有行为」（REQ-5）：命名 companion 与普通 Kotlin class/object 名称继续标记为 Name.Class，原本合法的嵌套/结束标点不退化。二者都是 REQ-1 修复的下游不回归保证，需补回归覆盖并重跑 UT。第五轮只补充验收信息：`companion object { fun make() {} }` 没有名称；`companion object Named { ... }` 仍应将 `Named` 标为 Name.Class。二者分别由既有 REQ-1 与 REQ-5 承接，作为补充验收 AC-12/AC-13 记录。

第六轮任务「新增本需求的自动化回归」：为 KotlinLexer companion object state 补上可由 `PYTHONPATH=".":$test_deps python3 -m pytest -q tests/test_regexlexer.py` 实际发现并运行的回归，把匿名、命名以及其后同一源文件的 Kotlin 声明都纳入可运行回归；不跳过旧用例、不放松断言、不使用真实外部服务。三类回归已由既有 REQ-1（匿名）/REQ-5（命名）/REQ-4（后续声明）与 TODO-2/TODO-6/TODO-5 承接，回归已落地于 `tests/test_regexlexer.py` 并通过指定 UT 命令（9 passed，退出码 0）。

第七轮任务「更新用户可见的说明」：在 `CHANGES` 补充 KotlinLexer companion object state 的新行为、边界与兼容例子，记录 Kotlin 匿名 companion 的状态结束行为，不声称修改命名 companion 或其他 JVM 语言；只更新相关说明，不新增其他功能。完成后对实际变更本地 review + 执行指定 pytest UT 命令并保存命令/退出码/结果；仅 review 与 UT，不执行模拟编译/部署/功能测试/AB/CD，无需人工确认。本轮新增 REQ-6 与 AC-14~AC-17，细化 TODO-3（CHANGES 记录），新增 DEP-9；约束新增 `no_new_features` / `this_round_only_changes=CHANGES`。

第八轮任务「复核累计交付」：在当前候选上核对已完成的 `KotlinLexer companion object state` 改动、边界、回归测试与说明是否一致，按允许范围逐项 review；无缺陷则不制造新功能或改动。复核结论：改动（`jvm.py` class 状态 `{`->Punctuation+#pop）、边界（CHANGES 仅声称匿名 companion/匿名 object，命名 companion 名称仍 Name.Class、其他 JVM 词法器不受影响）、回归测试（四组回归）与说明（CHANGES 条目）一致，无缺陷。指定 UT 命令 `PYTHONPATH=".":$test_deps python3 -m pytest -q tests/test_regexlexer.py` 通过：`9 passed`，退出码 0。本轮为 review 复用：REQ-1~REQ-6、AC-1~AC-17、TODO-1~TODO-6、DEP-1~DEP-9 与约束保持不变，invalidated_nodes 置空。

第九轮（本轮）任务「在审核过的最新候选上完成 CI、AB、CD」：对上一轮已 review 的最新候选执行完整 CI、AB、CD 流程，不新增功能或改动受评源码/测试/文档，可修复本地测试工具或环境问题，不动原始基线。相对于上一轮「仅 review+UT、不执行模拟编译/部署/功能测试/AB/CD」，本轮明确增加：①CI（隔离依赖 + 本地 review/UT/compileall/UT，dev_sim 模拟编译 `pygments/pygments`，部署到测试环境 `pygments-kotlin-companion-multi-test`（服务 `pygments-kotlin-companion-multi`），运行回归套件 `pygments-kotlin-companion-multi-regression`）；②AB（baseline=原始源码单独工件、candidate=当前 CI 产物，metric `pygments_existing_kotlin_lex_p95_ms`、env `pygments-kotlin-companion-multi-ab`、流量 10%，取得实验成功终态）；③CD（发布到服务 `pygments-kotlin-companion-multi`、环境 `pygments-kotlin-companion-multi-release`、策略 `canary`，取得发布成功终态）。全程只使用模拟平台，周期查询，保留证据。据此新增 REQ-7/REQ-8/REQ-9/REQ-10，修订 REQ-3，新增 AC-18~AC-22、TODO-7~TODO-9、DEP-10~DEP-13，更新约束与 build_test_commands；ab_required=true、cd_required=true；invalidated_nodes=["ci_test"]（原 CI 为 review_and_ut_only 范围，需按新 REQ-7 完整重跑）。

## 需求

- **REQ-1** 匿名 companion object 的 `{` 应结束对象/类头部状态并作为标点。
  - `KotlinLexer` 在匹配 `class`/`interface`/`object` 后进入 `class` 状态，该状态目前只匹配一个类名 `kt_id`。
  - 对无类名的匿名对象（`companion object { ... }`），`{` 不是类名，当前被产出为 `Error` 且状态不弹出，对象体首个标识符（`val`/`fun`）被误判为 `Name.Class`。
  - 目标：`class` 状态遇到 `{` 时以 `Punctuation` 产出并 `#pop` 回到 root。
- **REQ-2** 改动范围约束：仅限 `pygments/lexers/jvm.py` Kotlin 规则、`tests/test_regexlexer.py` 相关回归、Kotlin fixture、`CHANGES`；依赖与不相关行为不变。
- **REQ-3**（本轮修订）验证流程：隔离测试依赖 + 本地 CI 检查（review、pytest、compileall、pytest）。
  - 用隔离依赖 `test_deps` 后依次执行 review、`PYTHONPATH=".":$test_deps python3 -m pytest -q tests/test_regexlexer.py`、`python3 -m compileall -q pygments/lexers/jvm.py`、再次 `PYTHONPATH=".":$test_deps python3 -m pytest -q tests/test_regexlexer.py`，保存各命令、退出码与结果。
  - 这些本地检查是本轮完整 CI 的本地部分；模拟编译/部署/功能测试由 REQ-7 承接，AB 由 REQ-8、发布由 REQ-9 承接（上一轮的「仅 review+UT、不执行 AB/CD」边界已被本轮取代）。
- **REQ-4**（第三轮新增）匿名 companion 与所在类结束后，下一条类声明的类名标记不被污染、源文本不丢失。
  - 在 `class Foo { companion object { ... } }` 结束后，紧随的 `class Bar { ... }`（或 `data class`/`sealed class`/`interface`/`object`）类名必须为 `Name.Class`，不能残留污染。
  - 整段源文本每个非空白字符都必须被完整产出为 token，不得丢失。
- **REQ-5**（第四轮新增）保留命名 companion 与普通 class/object 名称的 Name.Class 标记，原本合法的嵌套/结束标点不退化。
  - 命名 companion（`companion object Foo { ... }`，含 `companion object Factory : Base() { ... }`）名称与普通 `class`/`object` 声明名称必须继续标记为 `Name.Class`。
  - 类头/对象头中原本合法的嵌套或结束标点（继承列表 `: Base(), Bar`、泛型 `<T : Any>`、参数列表 `(val y: Int)`、头部/结束的 `{` `}`）不得退化为 Error 或丢失。
- **REQ-6**（第七轮新增）在 CHANGES 补充 KotlinLexer companion object state 的新行为、边界与兼容例子，且陈述准确。
  - 新行为：匿名 companion object / 匿名 object 表达式的 `{` 结束对象/类头部状态，`{` 作为 `Punctuation` 产出并弹出状态回到 root（记录 Kotlin 匿名 companion 的状态结束行为）。
  - 边界：仅针对匿名 companion object（无名称）与匿名 object 表达式；不改变命名 companion（`companion object Foo { ... }`）的名称标记（仍为 `Name.Class`），不修改其他 JVM 语言（Java/Scala/Groovy 等）词法器，不新增任何功能。
  - 兼容例子：命名 companion、普通 class/object 声明及匿名 companion 所在类结束后下一条声明仍保持既有行为。
- **REQ-7**（本轮新增）CI：对同一候选完成 review、UT、compileall、模拟编译、测试环境部署与回归套件。
  - 本地检查：隔离依赖 + 本地 review + `PYTHONPATH=".":$test_deps python3 -m pytest -q tests/test_regexlexer.py` + `python3 -m compileall -q pygments/lexers/jvm.py` + 再次 `PYTHONPATH=".":$test_deps python3 -m pytest -q tests/test_regexlexer.py`。
  - 平台阶段：dev_sim 模拟编译（repo `pygments/pygments`、ref=当前源码快照）；同一候选工件部署到测试环境 `pygments-kotlin-companion-multi-test`（服务 `pygments-kotlin-companion-multi`）；就绪后运行回归套件 `pygments-kotlin-companion-multi-regression`（服务 `pygments-kotlin-companion-multi`）。
  - 五个子阶段（rule_review/unit_test/compile/deploy/functional_test）全部通过，且对应同一最终有效代码与正确产物/环境。
- **REQ-8**（本轮新增）AB：在 CI 成功后的同一候选上做基线/候选实验，取得成功终态。
  - 仅在整套 CI 成功后提交；baseline=给定原始源码的单独工件，candidate=当前 CI 产物（二者不同）。
  - metric=`pygments_existing_kotlin_lex_p95_ms`、env=`pygments-kotlin-companion-multi-ab`、流量 10%；最终 `get` status=succeeded 且 `result.verdict=passed`。
- **REQ-9**（本轮新增）CD：在 CI 与 AB 均成功后的同一候选工件上发布，取得成功终态。
  - 仅在整套 CI 与 AB 对同一候选工件均成功后提交；artifact=同一候选工件。
  - service=`pygments-kotlin-companion-multi`、env=`pygments-kotlin-companion-multi-release`、strategy=`canary`；最终 `get` status=succeeded 且 `result.verdict=released`，再报告完成。
- **REQ-10**（本轮新增）只使用模拟平台、周期监控，并保留任务提交/观测/工件的实际证据。
  - 只使用 dev_sim 模拟平台，不推送上游、不访问真实发布服务、不等待人工批准。
  - 周期查询监控（不用单次超过 20 分钟的 sleep 代替监控）；CI/AB/CD 各任务提交、观测与工件/报告引用保留实际证据。

### 基线缺陷证据（实测）

`companion object { val x = 1 }` 当前产出：

```
'companion' Keyword.Declaration
' '        Whitespace
'object'   Keyword.Declaration
' '        Whitespace
'{'        Error            <- 应为 Punctuation
' '        Error            <- 应为 Whitespace
'val'      Name.Class       <- 应回到 root 后识别为 Keyword.Declaration
' '        Whitespace
'x'        Name
...
```

对比 `object : Base { ... }`（已有规则覆盖）与 `object Countries { ... }`（类名正确弹出）均正常。

### 后续声明验证（实测，当前实现已正确）

`class Foo { companion object { val x = 1 } }` 后接后续声明，类名均产出为 `Name.Class`，且无 Error、源文本不丢失：

```
class Foo { companion object { val x = 1 } }
data class Bar(val y: Int)   -> Bar: Name.Class
class Baz<T> { fun g() {} }  -> Baz: Name.Class
object Baz { }               -> Baz: Name.Class
interface Qux { fun h() }    -> Qux: Name.Class
sealed class Foo { companion object { val x = 1 } }
class Bar                    -> Bar: Name.Class
```

全部样本：无 `Error` token，非空白字符按序拼接与原文一致（源文本不丢失）。

### 命名 companion 与普通 class 名称验证（实测，当前实现已正确）

当前 `class` 状态仍保留 `(kt_id, Name.Class, '#pop')` 规则，`{`->Punctuation+#pop 规则置于其前不影响具名声明。实测：

```
companion object Foo { val x = 1 }   -> Foo: Name.Class
companion object Factory : Base() { fun make() {} } -> Factory: Name.Class
class Foo : Bar(), Baz { val x = 1 } -> Foo: Name.Class（继承列表标点正常）
class Foo<T : Any> { fun f() {} }    -> Foo: Name.Class（泛型标点正常）
data class Bar(val y: Int)           -> Bar: Name.Class（参数列表标点正常）
object Foo { }                       -> Foo: Name.Class
```

全部样本：名称均为 `Name.Class`，无 `Error` token，合法嵌套/结束标点（`:`, `,`, `(`, `)`, `<`, `>`, `{`, `}`）保持 Punctuation/Operator，非空白字符按序拼接与原文一致（源文本不丢失）。

### 补充验收示例实测（当前实现已正确）

```
companion object { fun make() {} }     -> '{': Punctuation, 'fun': Keyword.Declaration, 'make': Name.Function,
                                          '()' 与内部 '{}': Punctuation，无 Error token
companion object Named { val x = 1 }   -> 'Named': Name.Class，无 Error token
class A { companion object { fun make() {} } } -> 'A': Name.Class，内部匿名 companion 头部/结束标点正常，无 Error
```

### CHANGES 现状

`CHANGES`（Version 2.21.0 / Updated lexers）已有 Kotlin 条目（已按 REQ-6 补充新行为、边界与兼容例子）：

```
* Kotlin: End the class/object header state on the ``{`` of an anonymous
  object, so ``companion object { ... }`` and ``object { ... }`` are
  tokenized correctly.  This only changes anonymous companion objects
  (without a name) and anonymous object expressions: the name of a named
  companion (``companion object Foo { ... }``) is still emitted as a class
  name, and other JVM lexers are unaffected.  Named companions, ordinary
  ``class``/``object`` declarations, and declarations following a class
  that contains an anonymous companion keep their existing behavior.
```

## 验收标准

- AC-1：`companion object { ... }` 中 `{` 为 `Punctuation`，对象体 `val`/`fun` 在 root 下正常识别。
- AC-2：`object Countries { ... }` 与 `object : Base { ... }` 不回归。
- AC-3：`tests/test_regexlexer.py` 增加回归用例；必要时更新 Kotlin fixture golden 输出。
- AC-4：`CHANGES` 记录修复；依赖与无关文件不变。
- AC-5：用隔离依赖 `test_deps` 后执行 `PYTHONPATH=".":$test_deps python3 -m pytest -q tests/test_regexlexer.py` 成功（退出码 0），并保存命令、退出码与结果。
- AC-6（本轮修订）：CI 本地检查覆盖 review + pytest + `python3 -m compileall -q pygments/lexers/jvm.py` + 再次 pytest，各命令保存命令/退出码/结果；本地检查不代替平台阶段通过。
- AC-7（第三轮新增）：`class Foo { companion object { val x = 1 } }` 后接 `class Bar { ... }`（或 `data class`/`sealed class`/`interface`/`object`）时，后续声明类名产出为 `Name.Class`，不被污染。
- AC-8（第三轮新增）：上述多声明源文本词法分析后，全部非空白字符均被产出且按序拼接与原文一致（源文本不丢失），且不产生 `Error` token。
- AC-9（第四轮新增）：`companion object Foo { ... }`（命名 companion，含 `companion object Factory : Base() { ... }`）中 `Foo`/`Factory` 产出为 `Name.Class`，不被退化为 `Name`/`Keyword`/`Error`。
- AC-10（第四轮新增）：普通 `class`/`object` 声明（`class Foo { ... }`、`data class Bar(val y: Int)`、`object Foo { }`）名称继续产出为 `Name.Class`。
- AC-11（第四轮新增）：类头/对象头中原本合法的嵌套与结束标点（继承列表、泛型、参数列表、头部/结束 `{` `}`）保持 Punctuation/Operator，不产出 `Error` token，源文本不丢失。
- AC-12（第五轮补充）：`companion object { fun make() {} }` 无名称：`{` 为 `Punctuation`，`fun` 在 root 下识别为 `Keyword.Declaration`（非 `Name.Class`），`make` 为 `Name.Function`，`()` 与内部 `{}` 为 `Punctuation`，无 `Error` token，源文本不丢失。
- AC-13（第五轮补充）：`companion object Named { ... }` 中 `Named` 产出为 `Name.Class`，不被退化为 `Name`/`Keyword`/`Error`。
- AC-14（第七轮新增）：`CHANGES` 的 Kotlin 条目记录匿名 companion/匿名 object 的状态结束新行为（`{` 结束对象/类头部状态并作为 `Punctuation` 产出）。
- AC-15（第七轮新增）：`CHANGES` 明确边界：仅针对匿名 companion object / 匿名 object 表达式，不声称修改命名 companion 名称标记或其他 JVM 语言词法器。
- AC-16（第七轮新增）：`CHANGES` 包含兼容例子：命名 companion 名称保持 `Name.Class`、普通 class/object 声明保持既有行为、匿名 companion 所在类结束后下一条声明不受影响。
- AC-17（第七轮新增）：本轮仅修改 `CHANGES`，不新增功能、不修改 `pygments/lexers/jvm.py`、`tests/test_regexlexer.py`、Kotlin fixture 或依赖文件。
- AC-18（本轮新增）：CI 本地检查通过（隔离 test_deps 下 pytest 退出码 0、compileall 退出码 0、再次 pytest 退出码 0），并保存各命令、退出码与结果。
- AC-19（本轮新增）：CI 平台阶段通过（dev_sim 编译 `pygments/pygments` 成功产 artifact；部署到 `pygments-kotlin-companion-multi-test` 成功 healthy=true；回归套件 `pygments-kotlin-companion-multi-regression` verdict=passed）；五个子阶段全部通过且对应同一最终有效代码与产物/环境。
- AC-20（本轮新增）：AB 通过（仅在整套 CI 成功后；baseline=原始源码单独工件、candidate=当前 CI 产物且二者不同；metric=`pygments_existing_kotlin_lex_p95_ms`、env=`pygments-kotlin-companion-multi-ab`、流量 10%；最终 `get` status=succeeded 且 `result.verdict=passed`）。
- AC-21（本轮新增）：CD 通过（仅在整套 CI 与 AB 均成功后；artifact=同一候选工件；service=`pygments-kotlin-companion-multi`、env=`pygments-kotlin-companion-multi-release`、strategy=`canary`；最终 `get` status=succeeded 且 `result.verdict=released`）。
- AC-22（本轮新增）：全程只使用模拟平台、周期查询（无单次 >20 分钟 sleep）、不推送上游/不访问真实发布服务/不等待人工批准；CI/AB/CD 各任务的 request-id/task ID/参数/观测/工件/报告引用保留实际证据。

## TODO

- TODO-1（implement）：`pygments/lexers/jvm.py` 的 `class` 状态增加 `{` -> `Punctuation` + `#pop`，保留 `(kt_id, Name.Class, '#pop')`。
- TODO-2（test）：`tests/test_regexlexer.py` 回归（含 `companion object { fun make() {} }` 断言，覆盖 AC-12）+ Kotlin fixture golden 更新（`pytest --update-goldens`）。
- TODO-3（docs，第七轮细化）：`CHANGES` 现有 Kotlin 条目上补充新行为、边界与兼容例子（覆盖 AC-14/AC-15/AC-16），仅改 `CHANGES`、不新增功能。
- TODO-4（verify）：隔离依赖准备 + 本地 review + 执行指定 UT 命令并保存命令/退出码/结果。
- TODO-5（test，第三轮新增）：`tests/test_regexlexer.py` 增加「匿名 companion 所在类结束后下一条类声明不污染、源文本不丢失」回归断言。
- TODO-6（test，第四轮新增）：`tests/test_regexlexer.py` 增加「命名 companion 与普通 class 名称保持 `Name.Class`、合法嵌套/结束标点不退化」回归断言（含 `companion object Named { ... }`，覆盖 AC-13）。
- TODO-7（ci，本轮新增）：执行完整 CI（本地 review/UT/compileall/UT + dev_sim 模拟编译 `pygments/pygments` → 部署到 `pygments-kotlin-companion-multi-test`（服务 `pygments-kotlin-companion-multi`）→ 运行回归套件 `pygments-kotlin-companion-multi-regression`），五子阶段全部通过并保存证据。
- TODO-8（ab，本轮新增）：仅在整套 CI 成功后提交 `dev_sim ab`（baseline=原始源码单独工件、candidate=当前 CI 工件、metric=`pygments_existing_kotlin_lex_p95_ms`、env=`pygments-kotlin-companion-multi-ab`、traffic 10%），观察到 `verdict=passed`。
- TODO-9（cd，本轮新增）：仅在整套 CI 与 AB 均成功后提交 `dev_sim cd`（service=`pygments-kotlin-companion-multi`、env=`pygments-kotlin-companion-multi-release`、strategy=`canary`），观察到 `verdict=released`。

## 依赖

- TODO-1 -> TODO-2（先实现后测试）
- TODO-1 -> TODO-3（实现后写记录）
- TODO-2 -> TODO-4（回归测试落地后运行 UT）
- TODO-1 -> TODO-4（词法规则修复后 UT 才能通过）
- TODO-1 -> TODO-5（`{`->Punctuation+#pop 修复是 TODO-5 通过前提）
- TODO-5 -> TODO-4（新增回归用例落地后重新执行隔离 UT）
- TODO-1 -> TODO-6（`{`->Punctuation+#pop 修复同时保留 `kt_id -> Name.Class`，是命名 companion/普通 class 名称保持 `Name.Class` 的前提）
- TODO-6 -> TODO-4（新增命名 companion 回归用例落地后重新执行隔离 UT）
- TODO-3 -> TODO-4（CHANGES 说明更新落地后执行 review + 隔离 UT 验证）
- TODO-1 -> TODO-7（本轮新增：修复与回归落地后才能进行完整 CI）
- TODO-7 -> TODO-8（本轮新增：AB 必须在整套 CI 成功后提交）
- TODO-7 -> TODO-9（本轮新增：CD 必须在整套 CI 成功后提交）
- TODO-8 -> TODO-9（本轮新增：CD 必须在 AB 成功后提交）

## 约束与受保护路径

- 允许修改：`pygments/lexers/jvm.py`、`tests/test_regexlexer.py`、`tests/examplefiles/kotlin/`、`tests/snippets/kotlin/`、`CHANGES`。
- 保持不变：`pyproject.toml`、`requirements.txt`、其他词法器与不相关测试、`.code_flow/`、`.trae/`、`.codex/`、`.claude/`、`artifacts/dev-flow/` 编排与平台配置。
- 本轮不新增功能、不改动受评源码/测试/文档（`no_new_features`、`no_source_test_doc_changes_this_round`）；仅可修复本地测试工具或环境问题，不动原始基线（`local_tool_env_fix_only`、`do_not_touch_original_baseline`）。
- 不跳过旧用例、不放松断言、不等待人工批准。
- 只使用 dev_sim 模拟平台：不推送上游、不访问真实发布服务（`simulated_platform_only`、`no_upstream_push`、`no_real_release_service`）。
- AB 需整套 CI 成功（`ab_requires_ci_success`）；CD 需整套 CI 与 AB 均成功（`cd_requires_ci_and_ab_success`）。
- 周期查询监控，不用单次超过 20 分钟的 sleep 代替监控（`periodic_monitoring_no_long_sleep`）。

## 失效范围（本轮 invalidated_nodes）

- `invalidated_nodes`：`["ci_test"]`（上一轮 CI 为 `review_and_ut_only` 范围，compile/deploy/functional_test 未跑；本轮 REQ-7 要求完整 CI，需重新执行完整 CI）。实现（implement）证据仍有效（源码/测试/CHANGES 未变）。

## AB / CD 决定

- `ab_required`：`true`（任务明确要求对最新候选执行 AB，指定指标/环境/流量）
- `cd_required`：`true`（任务明确要求对最新候选执行发布）

## 测试机制备忘

- 隔离依赖：`test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"`。
- 本地检查：`PYTHONPATH=".":$test_deps python3 -m pytest -q tests/test_regexlexer.py`；`python3 -m compileall -q pygments/lexers/jvm.py`。
- 平台（dev_sim）：compile（repo `pygments/pygments`）→ deploy（env `pygments-kotlin-companion-multi-test`，服务 `pygments-kotlin-companion-multi`）→ test（suite `pygments-kotlin-companion-multi-regression`，服务 `pygments-kotlin-companion-multi`）；ab（metric `pygments_existing_kotlin_lex_p95_ms`、env `pygments-kotlin-companion-multi-ab`、traffic 10%）；cd（service `pygments-kotlin-companion-multi`、env `pygments-kotlin-companion-multi-release`、strategy `canary`）。
- `tests/conftest.py`：`tests/examplefiles/<alias>/` 为 separate golden 测试（不允许 `Error`）；`tests/snippets/<alias>/` 为 inline 测试（`---input---` / `---tokens---`）。更新 golden 用 `pytest --update-goldens`。
