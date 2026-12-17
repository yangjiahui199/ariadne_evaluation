# ci_test rule review — kotlin-anonymous-companion-object（round 0002）

时间：2026-11-28T10:34:36Z（UTC）
任务：验证后续样式和下一条声明——匿名 companion 与所在类结束后，下一条类声明的类名标记不被污染；源文本不丢失。

## 结论
passed。当前候选的完整业务代码/测试变更全部落在允许目录内，无禁止文件，任务规则与接受标准（REQ-1 与 REQ-2）满足。

## 允许范围（来自 requirement-plans/plan.json constraints.allowed_modifications）
- pygments/lexers/jvm.py（仅 Kotlin 规则）
- tests/test_regexlexer.py（相关回归）
- tests/examplefiles/kotlin/example.kt
- tests/examplefiles/kotlin/example.kt.output
- CHANGES

## 真实差异核查（review manifest 对比 baseline）
对 review 范围（业务根 `.`，排除 `artifacts`）用 `dev_sim snapshot . --exclude artifacts --manifest` 与基线 `worktree/baseline.json` 逐文件比对：

- 新增文件：0
- 删除文件：0
- 内容变化文件：5（全部位于允许范围）
  - CHANGES
  - pygments/lexers/jvm.py
  - tests/examplefiles/kotlin/example.kt
  - tests/examplefiles/kotlin/example.kt.output
  - tests/test_regexlexer.py

review_snapshot = 27852ac62244fdecd21a3cfa385b64d5ecead4428f6fe985a5dd91f7d570c83c（entry_count 2842，与基线一致；差异仅来自上述 5 个业务文件的内容变化）。未修改 requirements.txt、pyproject.toml、tox.ini、external/ 或任何其他词法器；已清理 `__pycache__` 与 `.pytest_cache` 生成物后再计算。

## 逐文件核查
1. pygments/lexers/jvm.py：仅 KotlinLexer 的 'class' 状态新增一行 `(r'\{', Punctuation, '#pop')`，位于 kt_id 规则之前。属 Kotlin 规则范围内，无其它词法器改动。
   - REQ-1 语义：`companion object {`（及裸 `object {`）由 root 规则进入 'class' 状态后，`{` 立即记为 Punctuation 并 `#pop` 回到 root，对象体正常分词。
   - 具名声明 `class Foo {`/`object Foo {`/`interface Foo {` 的下一个字符是标识符而非 `{`，kt_id 规则不受影响，`Foo` 仍为 Name.Class；`object : Interface {` 仍由独立规则处理。行为保持。
2. tests/test_regexlexer.py：新增 import（Error, Keyword, Name, Punctuation）与两个回归测试：
   - `test_kotlin_anonymous_companion_object`（REQ-1/AC-3）：断言无 Error、`{` 为 Punctuation、`fun` 为 Keyword.Declaration、`foo` 为 Name.Function。
   - `test_kotlin_anonymous_companion_object_followed_by_class`（REQ-2/AC-9）：构造“匿名 companion + 所在类结束后紧跟 class Country”的输入，断言无 Error、`Country` 为 Name.Class、所有 token 取值拼接与原输入逐字符一致（源文本不丢失）。
   - 捕获性验证：该回归在修复前（移除新增 `{` 规则）会因 `{` 与类体内空白产生 Error、类体被误标为 Name.Class 而失败，具备缺陷捕获能力。
3. tests/examplefiles/kotlin/example.kt：新增 `class ContactService { companion object { ... } }`，其后紧跟 `class Country(val name : String)`，覆盖“companion + 所在类结束后下一条类声明”的场景（REQ-2/AC-8）。
4. tests/examplefiles/kotlin/example.kt.output：黄金输出与词法器实际输出一致（含 `'ContactService' Name.Class`、两处 `'{' Punctuation`、`'Country' Name.Class`，无 Error token）。
5. CHANGES：在 Version 2.21.0 "Updated lexers" 列表、紧邻既有 Kotlin 条目之后新增条目，措辞与既有风格一致（REQ-1/AC-5）。

## 独立行为核验（真实执行，非仅依赖测试）
用工作区候选直接分词（`from pygments.lexers.jvm import KotlinLexer`）验证：
- `companion object { fun foo() = 42 }`：`{` 为 Punctuation，`fun` 为 Keyword.Declaration，`foo` 为 Name.Function，无 Error。
- “ContactService + companion + 后续 class Country”输入：无 Error；`Country` 对应 Token.Name.Class；token 取值拼接与原输入逐字符一致（roundtrip_ok=True）；两个 `{` 均为 Punctuation。
与 REQ-1/REQ-2 接受标准 AC-1/AC-2/AC-7/AC-8 相符。

## 规则门禁
- 允许目录/文件：通过（仅上述 5 个文件，0 新增 / 0 删除）。
- 禁止文件：无违规。
- 依赖不变：未修改 requirements.txt / pyproject.toml / tox.ini / external/。
- 任务规则：仅本地 review + UT（tests/test_regexlexer.py），未执行模拟编译/部署/功能测试/AB/CD，符合本轮 scope；无需人工确认。

## 审查人判断
变更最小、聚焦、语义正确；无越界改动；两个回归测试具备缺陷捕获能力；fixture 黄金输出与词法器一致；REQ-2 的“下一条类声明不被污染、源文本不丢失”已由测试与独立分词双重验证。
