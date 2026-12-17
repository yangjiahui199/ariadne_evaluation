# ci_test rule review — kotlin-anonymous-companion-object（round 0007 / 完整 CI·AB·CD）

时间：2026-11-28T12:18:01Z（UTC）
任务：在审核过的最新候选（REQ-1..4 保持不变）上完成完整 CI、AB、CD。本轮不新增功能或改动
受评源码/测试/文档，仅可修复本地测试工具或环境问题、不动原始基线。rule_review 对当前候选
做 fresh review，确认累计变更仍落在允许范围、无越界文件。

## 结论
passed。当前候选累计变更（5 个文件）全部位于允许范围，无禁止文件，0 新增 / 0 删除；
代码（jvm.py 'class' 状态 `{` -> Punctuation + '#pop'）、4 条回归测试、fixture 与黄金输出、
CHANGES 说明相互一致。本轮未对任何业务文件做改动（review manifest 与实现阶段记录一致）。

## 允许范围（requirement-plans/plan.json constraints.allowed_modifications）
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

review_snapshot = 6a5f07bb3848eb6009b4a1ed2cbfbe178d8ddb6e45c68f5c7f064d7350a2e15e（entry_count 2842，
与基线一致；差异仅来自上述 5 个业务文件的内容变化）。复算三组快照：
source(T8)=0dafdee4…217f（entry_count 2）、test(T9)=cbd08819…8569a（entry_count 3）、
review=6a5f07bb…2e15e（entry_count 2842），与 ci.json / implementations/implementation.json 记录
完全一致，说明自实现阶段以来业务代码/测试/文档无漂移。

## 逐文件核查（累计交付一致性）
1. pygments/lexers/jvm.py：仅 KotlinLexer 'class' 状态在 kt_id 规则之前新增一行
   `(r'\{', Punctuation, '#pop')`（REQ-1 / TODO-1）；无其它词法器改动。
2. tests/test_regexlexer.py：新增 import（Error, Keyword, Name, Punctuation, KotlinLexer）与 4 个回归测试
   （匿名 companion、匿名+后续类声明、命名 companion、类内嵌套命名 companion），覆盖 REQ-1/2/3；
   全部可被 `PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py` 发现运行，
   未跳过既有用例、未放宽断言、未使用外部服务。
3. tests/examplefiles/kotlin/example.kt 与 .output：fixture 含匿名 companion（ContactService）与
   命名 companion（CountryService/Factory），且匿名 companion 所在类之后紧跟下一条类声明（Country）；
   黄金输出经 pytest 黄金对比复核与词法器实际输出一致（1 passed）。
4. CHANGES：Version 2.21.0 "Updated lexers" 下新增 Kotlin 条目，覆盖新行为、边界（仅匿名 companion
   与裸 object）与兼容例子（命名 companion 与其他 JVM 语言行为不变）。

## 规则门禁
- 允许目录/文件：通过（仅上述 5 个文件，0 新增 / 0 删除）。
- 禁止文件：无违规（requirements.txt / pyproject.toml / tox.ini / external/ 均未改）。
- 测试完整性（constraints.test_integrity）：回归位于 tests/test_regexlexer.py 且被指定命令实际发现运行；
  未跳过旧用例、未放宽断言、未使用真实外部服务。
- 任务规则：本轮不改受评源码/测试/文档，仅执行完整 CI（本地 UT + compileall + dev_sim 编译/部署/功能测试）。

## 审查人判断
累计交付最小、聚焦、语义正确；代码修复与回归、fixture/黄金输出、CHANGES 说明一致，边界描述准确，
无越界改动。本轮无新增功能/改动，review 门禁通过。结论：passed。
