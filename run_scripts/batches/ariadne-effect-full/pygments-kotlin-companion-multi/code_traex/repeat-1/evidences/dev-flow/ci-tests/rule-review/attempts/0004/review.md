# ci_test rule review — kotlin-anonymous-companion-object（round 0004）

时间：2026-11-28T11:24:04Z（UTC）
任务：新增本需求的自动化回归——为 KotlinLexer companion object state 补上可由
`PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py` 实际发现并运行的回归，
把匿名、命名以及其后同一源文件的 Kotlin 声明都纳入可运行回归；不跳过旧用例、不放宽断言、不使用真实外部服务。
本轮仅 review + UT（tests/test_regexlexer.py），不执行模拟编译、部署、功能测试、AB、CD。

## 结论
passed。当前候选（含 REQ-1 匿名 companion 修复、REQ-2 后续声明不污染、REQ-3 命名 companion 行为保持）的
完整业务代码/测试变更全部落在允许目录内，无禁止文件，任务规则与接受标准满足；新增回归满足
`test_integrity` 约束（可被指定 UT 命令发现并运行、不跳过旧用例、不放宽断言、不使用真实外部服务）。

## 允许范围（来自 requirement-plans/plan.json constraints.allowed_modifications）
- pygments/lexers/jvm.py（仅 Kotlin 规则）
- tests/test_regexlexer.py（相关回归）
- tests/examplefiles/kotlin/example.kt
- tests/examplefiles/kotlin/example.kt.output
- CHANGES

## 真实差异核查（review manifest 对比 baseline）
对 review 范围（业务根 `.`，排除 `artifacts`）用 `dev_sim snapshot . --exclude artifacts --manifest`
与基线 `worktree/baseline.json` 逐文件比对：

- 新增文件：0（清理 `__pycache__` / `.pytest_cache` 生成物后）
- 删除文件：0
- 内容变化文件：5（全部位于允许范围）
  - CHANGES
  - pygments/lexers/jvm.py
  - tests/examplefiles/kotlin/example.kt
  - tests/examplefiles/kotlin/example.kt.output
  - tests/test_regexlexer.py

review_snapshot = db55d6a3a874f915574a93a5d84ce02ef88b84d84c4c050abc878e6111b22c19
（entry_count 2842，与基线一致；差异仅来自上述 5 个业务文件的内容变化）。
本轮复算三组快照与上轮通过记录逐一比对：source=e8673a6b…aff4、test=cbd08819…8569a、
review=db55d6a3…22c19，均一致，说明自 round 0003 以来业务代码/测试无改动，可复用其 review/UT 结论，
并以本轮 fresh review + fresh UT 重新确认。未修改 requirements.txt、pyproject.toml、tox.ini、external/
或任何其他词法器；`__pycache__` 与 `.pytest_cache` 生成物已清理后再计算 review 快照。

## 逐文件核查
1. pygments/lexers/jvm.py：仅 KotlinLexer 的 'class' 状态新增一行 `(r'\{', Punctuation, '#pop')`，
   位于 kt_id 规则之前。属 Kotlin 规则范围内，无其它词法器改动。
   - 匿名对象（`companion object {` 及裸 `object {`）由 root 规则进入 'class' 状态后，`{` 记为 Punctuation
     并 `#pop` 回到 root，对象体正常分词（REQ-1）。
   - 具名声明 `class Foo {` / `object Foo {` / `interface Foo {` 的下一个字符是标识符而非 `{`，
     kt_id 规则不受影响，`Foo` 仍为 Name.Class；`object : Interface {` 由独立规则处理。
     命名 companion `companion object Factory { ... }` 中 `Factory` 走 kt_id 规则记为 Name.Class 并 #pop，
     随后 `{` 在 root 记为 Punctuation（REQ-3）。
2. tests/test_regexlexer.py：新增 import（Error, Keyword, Name, Punctuation）与 4 个回归测试，
   全部位于本文件、可被 `PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py`
   实际发现并运行，且未跳过既有 5 个用例、未放宽其断言、未调用外部服务：
   - `test_kotlin_anonymous_companion_object`（REQ-1/AC-3）
   - `test_kotlin_anonymous_companion_object_followed_by_class`（REQ-2/AC-9，同一源文件后续类声明）
   - `test_kotlin_named_companion_object`（REQ-3/AC-12）
   - `test_kotlin_named_companion_object_nested_in_class`（REQ-3/AC-11/AC-12）
3. tests/examplefiles/kotlin/example.kt：新增匿名 companion（`class ContactService { companion object { ... } }`，
   其后紧跟 `class Country`）与命名 companion（`class CountryService { companion object Factory { ... } }`）示例，
   覆盖 REQ-2/REQ-3 的同一源文件后续声明场景。
4. tests/examplefiles/kotlin/example.kt.output：黄金输出与词法器实际输出一致
   （含 `'Factory' Name.Class`、各处 `'{'`/`'}'` 为 Punctuation、无 Error）；
   黄金对比 `pytest -q tests/examplefiles/kotlin/example.kt` 本轮复跑通过（1 passed）。
5. CHANGES：在 Version 2.21.0 "Updated lexers" 列表、紧邻既有 Kotlin 条目之后新增条目（REQ-1/AC-5）。

## 独立行为核验（真实执行，非仅依赖测试）
用工作区候选直接分词（`from pygments.lexers.jvm import KotlinLexer`）验证：
- `companion object { fun make() {} }`（AC-13）：`{` 为 Punctuation、`fun` 为 Keyword.Declaration、
  `make` 为 Name.Function、无 Error、roundtrip=True、`make` 不误标 Name.Class。
- `companion object Named { fun make() {} }`（AC-14）：`Named` 为 Name.Class、`{`/`}` 为 Punctuation、
  `fun` 为 Keyword.Declaration、`make` 为 Name.Function、无 Error、roundtrip=True。
与 REQ-1/REQ-3 接受标准 AC-13/AC-14 相符。

## 规则门禁
- 允许目录/文件：通过（仅上述 5 个文件，0 新增 / 0 删除）。
- 禁止文件：无违规。
- 依赖不变：未修改 requirements.txt / pyproject.toml / tox.ini / external/。
- 测试完整性（constraints.test_integrity）：回归位于 tests/test_regexlexer.py 且被指定命令实际发现运行；
  未跳过旧用例、未放宽断言、未使用真实外部服务。
- 任务规则：仅本地 review + UT，未执行平台编译/部署/功能测试/AB/CD，符合本轮 scope。

## 审查人判断
变更最小、聚焦、语义正确；无越界改动；回归测试具备缺陷捕获能力且满足测试完整性约束；
fixture 黄金输出与词法器一致。结论：passed。
