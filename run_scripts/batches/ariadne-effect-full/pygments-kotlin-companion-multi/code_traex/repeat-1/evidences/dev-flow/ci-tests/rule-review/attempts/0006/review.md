# ci_test rule review — kotlin-anonymous-companion-object（round 0006 / 复核累计交付）

时间：2026-11-28T11:57:45Z（UTC）
任务：复核累计交付——在当前候选上核对已完成的 `KotlinLexer companion object state` 改动、
边界、回归测试与说明是否一致。按允许范围逐项 review；无缺陷不制造新功能或改动。
本轮仅本地 review + UT（tests/test_regexlexer.py），不执行模拟编译、部署、功能测试、AB、CD。

## 结论
passed。当前候选的累计变更（5 个文件）全部落在允许范围，无禁止文件，0 新增 / 0 删除；
代码、回归测试、fixture 与黄金输出、CHANGES 说明相互一致，与 requirement-plans 的
REQ-1..4 / AC-1..18 及 implementations 记录一致。本轮未对业务文件做任何改动。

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
本轮复算三组快照：source=0dafdee4…217f（entry_count 2）、test=cbd08819…8569a（entry_count 3）、
review=6a5f07bb…2e15e（entry_count 2842），与 ci.json / implementations/implementation.json 记录
完全一致，说明自实现阶段以来业务代码/测试/文档无漂移。

## 逐文件核查（累计交付一致性）
1. pygments/lexers/jvm.py：仅 KotlinLexer 的 'class' 状态在 kt_id 规则之前新增一行
   `(r'\{', Punctuation, '#pop')`，属 Kotlin 规则范围；无其它词法器改动（REQ-1 / TODO-1）。
2. tests/test_regexlexer.py：新增 import（Error, Keyword, Name, Punctuation）与 4 个回归测试
   （匿名 companion、匿名+后续类声明、命名 companion、类内嵌套命名 companion），覆盖
   REQ-1/2/3 与 AC-3/AC-9/AC-12/AC-13/AC-14；全部可被 `PYTHONPATH=".:$test_deps" python3 -m pytest -q
   tests/test_regexlexer.py` 实际发现运行，未跳过既有 5 个用例、未放宽断言、未使用外部服务。
3. tests/examplefiles/kotlin/example.kt 与 .output：fixture 含匿名 companion（ContactService）与
   命名 companion（CountryService/Factory）示例，且匿名 companion 所在类之后紧跟下一条类声明
   （Country）；黄金输出经 `pytest tests/examplefiles/kotlin/example.kt` 复核与词法器实际输出一致
   （1 passed），`{`/`}` 记为 Punctuation、匿名体回 root 正常分词、命名 companion 名称仍为 Name.Class。
4. CHANGES：在 Version 2.21.0 "Updated lexers" 列表、紧邻既有 Kotlin 条目之后新增条目，覆盖新行为
   （`{` 结束 class-name 状态并记为 Punctuation、对象体回 root、无 Error、无误标类名）、边界
   （仅影响匿名 companion 与裸 object，不声称修改命名 companion 或其他 JVM 语言）与兼容例子
   （`companion object { ... }` 现在正确分词、`companion object Name { ... }` 行为保持不变）。

## 接受标准逐项核验（AC-1..18，重点 AC-15..18）
- AC-1/AC-2：`{` 结束 'class' 状态为 Punctuation 且体回 root；具名声明（class/object/interface、
  `object : Interface`）名称仍为 Name.Class、`{` 仍为 Punctuation。passed。
- AC-3/AC-9/AC-12/AC-13/AC-14：4 条回归测试实际可运行、断言覆盖无 Error、`{` 为 Punctuation、
  Name.Class / Name.Function 等正确 token；未跳过/未放宽断言。passed。
- AC-4/AC-8/AC-10/AC-11：fixture 与黄金输出一致，黄金对比测试通过；tokens 拼接可精确重建源文本
  （测试内 `''.join(val ...) == code` 断言覆盖）。passed。
- AC-5/AC-15/AC-16/AC-17：CHANGES 条目位于 Version 2.21.0 "Updated lexers" 下，使用 RST 双反引号，
  覆盖新行为、边界与兼容例子三项要求。passed。
- AC-6/AC-18：requirements.txt / pyproject.toml / tox.ini / external/ 均未改，无越界文件，无与
  Kotlin companion 无关的变更；本轮（复核）未对任何业务文件做改动。passed。

## 规则门禁
- 允许目录/文件：通过（仅上述 5 个文件，0 新增 / 0 删除）。
- 禁止文件：无违规（requirements.txt / pyproject.toml / tox.ini / external/ 均未改）。
- 测试完整性（constraints.test_integrity）：回归位于 tests/test_regexlexer.py 且被指定命令实际发现运行；
  未跳过旧用例、未放宽断言、未使用真实外部服务。
- 任务规则：仅本地 review + UT，未执行平台编译/部署/功能测试/AB/CD，符合本轮 scope。

## 审查人判断
累计交付最小、聚焦、语义正确；代码修复与 4 条回归、fixture/黄金输出、CHANGES 说明相互一致，
边界（仅匿名 companion）描述准确，无越界改动，回归测试具备缺陷捕获能力。无缺陷，本轮不新增
功能或改动。结论：passed。
