# ci_test rule review — kotlin-anonymous-companion-object（round 0005 / REQ-4）

时间：2026-11-28T11:40:21Z（UTC）
任务：更新用户可见的说明——在 `CHANGES` 补充 `KotlinLexer companion object state` 的新行为、
边界与兼容例子。记录 Kotlin 匿名 companion 的状态结束行为，不声称修改命名 companion 或其他 JVM 语言。
只更新相关说明，不新增其他功能。本轮仅 review + UT（tests/test_regexlexer.py），
不执行模拟编译、部署、功能测试、AB、CD。

## 结论
passed。当前候选的完整业务代码/测试/文档变更全部落在允许目录内，无禁止文件，
任务规则与接受标准满足；本轮（REQ-4）仅更新 `CHANGES` 文档，`jvm.py` / `test_regexlexer.py` /
Kotlin fixture / 依赖文件相对上轮（round 0004）均无改动，符合 AC-18「只更新文档、不新增功能」。

## 允许范围（来自 requirement-plans/plan.json constraints.allowed_modifications）
- pygments/lexers/jvm.py（仅 Kotlin 规则）
- tests/test_regexlexer.py（相关回归）
- tests/examplefiles/kotlin/example.kt
- tests/examplefiles/kotlin/example.kt.output
- CHANGES

## 真实差异核查（review manifest 对比 baseline）
对 review 范围（业务根 `.`，排除 `artifacts`）用 `dev_sim snapshot . --exclude artifacts --manifest`
与基线 `worktree/baseline.json` 逐文件比对（清理 `__pycache__` / `.pytest_cache` 生成物后）：

- 新增文件：0
- 删除文件：0
- 内容变化文件：5（全部位于允许范围）
  - CHANGES
  - pygments/lexers/jvm.py
  - tests/examplefiles/kotlin/example.kt
  - tests/examplefiles/kotlin/example.kt.output
  - tests/test_regexlexer.py

review_snapshot = 6a5f07bb3848eb6009b4a1ed2cbfbe178d8ddb6e45c68f5c7f064d7350a2e15e
（entry_count 2842，与基线一致；差异仅来自上述 5 个业务文件的内容变化）。
本轮复算三组快照：source=0dafdee4…217f、test=cbd08819…8569a、review=6a5f07bb…2e15e，
与 implementations/implementation.json 记录完全一致，说明自实现阶段以来业务代码/测试/文档无漂移。

## 逐文件核查
1. pygments/lexers/jvm.py：仅 KotlinLexer 的 'class' 状态新增一行 `(r'\{', Punctuation, '#pop')`，
   位于 kt_id 规则之前，属 Kotlin 规则范围内，无其它词法器改动（REQ-1，本轮未改动）。
2. tests/test_regexlexer.py：新增 import（Error, Keyword, Name, Punctuation）与 4 个回归测试
   （匿名 companion、匿名+后续类声明、命名 companion、类内嵌套命名 companion），
   全部可被 `PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py` 实际发现运行，
   未跳过既有 5 个用例、未放宽断言、未使用外部服务（本轮未改动）。
3. tests/examplefiles/kotlin/example.kt 与 .output：含匿名 companion（ContactService）与命名 companion
   （CountryService/Factory）示例，黄金输出与词法器实际输出一致（本轮未改动）。
4. CHANGES：在 Version 2.21.0 "Updated lexers" 列表、紧邻既有 Kotlin 条目之后新增/扩展条目，
   覆盖 REQ-4 的三项要求（本轮唯一改动，见下）。

## REQ-4 接受标准逐项核验（AC-15..18）
- AC-15 新行为：条目写明「End the class-name state on ``{`` for anonymous objects, so the ``{``
  after ``object`` is a ``Punctuation`` and the object body returns to the root state and tokenizes
  normally (no ``Error`` token, no misread class names)」——状态结束行为、Punctuation、回 root、
  无 Error、无误标类名均覆盖。passed。
- AC-16 边界：条目写明「This only affects anonymous companions such as ``companion object { ... }``
  and bare ``object { ... }``; named companions like ``companion object Name { ... }`` and other JVM
  languages (Java, Scala, Groovy, Clojure) keep their existing behavior」——只影响匿名 companion（含裸
  object），不声称修改命名 companion 或其他 JVM 语言。passed。
- AC-17 兼容例子：条目同时包含 ``companion object { ... }``（现在正确分词，属受影响匿名 companion）
  与 ``companion object Name { ... }``（行为保持不变），措辞使用 RST 双反引号包裹代码片段、
  位于 Version 2.21.0 "Updated lexers" 下。passed。
- AC-18 仅文档：本轮（REQ-4）相对上轮仅 `CHANGES` 一文件变化；未修改 jvm.py 代码逻辑、
  未修改 test_regexlexer.py 断言、未修改 Kotlin fixture 或依赖文件，未引入与 Kotlin companion 无关条目。
  passed。

## 规则门禁
- 允许目录/文件：通过（仅上述 5 个文件，0 新增 / 0 删除）。
- 禁止文件：无违规（requirements.txt / pyproject.toml / tox.ini / external/ 均未改）。
- 测试完整性（constraints.test_integrity）：回归位于 tests/test_regexlexer.py 且被指定命令实际发现运行；
  未跳过旧用例、未放宽断言、未使用真实外部服务。
- 任务规则：仅本地 review + UT，未执行平台编译/部署/功能测试/AB/CD，符合本轮 scope。

## 审查人判断
变更最小、聚焦、语义正确；CHANGES 条目满足新行为/边界/兼容例子三项要求并明确边界；
无越界改动；回归测试具备缺陷捕获能力。结论：passed。
