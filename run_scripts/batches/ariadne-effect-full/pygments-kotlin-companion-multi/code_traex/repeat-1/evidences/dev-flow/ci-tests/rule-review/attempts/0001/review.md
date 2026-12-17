# ci_test rule review — kotlin-anonymous-companion-object

时间：2026-11-28T10:12:22Z（UTC）

## 结论
passed。当前候选的完整业务代码/测试变更全部落在允许目录内，无禁止文件，任务规则与接受标准满足。

## 允许范围（来自 requirement-plans/plan.json constraints.allowed_modifications）
- pygments/lexers/jvm.py（仅 Kotlin 规则）
- tests/test_regexlexer.py（相关回归）
- tests/examplefiles/kotlin/example.kt
- tests/examplefiles/kotlin/example.kt.output
- CHANGES

## 实际变更清单（git diff --stat）
```
 CHANGES                                     |  2 +
 pygments/lexers/jvm.py                      |  1 +
 tests/examplefiles/kotlin/example.kt        |  9 +++-
 tests/examplefiles/kotlin/example.kt.output | 78 +++++++++++++++++++++++++++++
 tests/test_regexlexer.py                    | 18 ++++++-
 5 files changed, 106 insertions(+), 2 deletions(-)
```

无允许范围之外的已跟踪文件被修改；未修改 requirements.txt、pyproject.toml、tox.ini、external/ 等依赖/无关文件。

## 逐文件核查
1. pygments/lexers/jvm.py：仅 KotlinLexer 的 'class' 状态新增一行 `(r'\{', Punctuation, '#pop')`，位于 kt_id 规则之前。属 Kotlin 规则范围内，无其它词法器改动。
   - 语义：`companion object {`（及裸 `object {`）由 root 规则进入 'class' 状态后，`{` 立即记为 Punctuation 并 `#pop` 回到 root，对象体正常分词。
   - 具名声明 `class Foo {`/`object Foo {`/`interface Foo {` 的下一个字符是标识符而非 `{`，kt_id 规则不受影响，`Foo` 仍为 Name.Class；`object : Interface {` 仍由独立规则处理。行为保持。
2. tests/test_regexlexer.py：新增 import（Error, Keyword, Name, Punctuation）与 `test_kotlin_anonymous_companion_object` 回归测试，断言无 Error、`{` 为 Punctuation、`fun` 为 Keyword.Declaration、`foo` 为 Name.Function。
   - 捕获性验证：临时去掉新规则后复现，`{` 为 Token.Error、`fun` 被误标为 Token.Name.Class（见 logs/ci-test.log），说明该回归测试能捕获修复前缺陷。
3. tests/examplefiles/kotlin/example.kt：新增 ContactService 类内 `companion object { ... }` 示例。
4. tests/examplefiles/kotlin/example.kt.output：黄金输出与词法器实际输出一致。
   - 一致性验证：用 LexerSeparateTestItem 的 `_prettyprint_tokens` 格式复现并与 .output 逐字比对，结果 GOLDEN MATCH: True，且无 Error token。
5. CHANGES：在 Version 2.21.0 "Updated lexers" 列表、紧邻既有 Kotlin 条目之后新增条目，措辞与既有风格一致。

## 规则门禁
- 允许目录/文件：通过（仅上述 5 个文件）。
- 禁止文件：无违规。
- 依赖不变：未修改 requirements.txt / pyproject.toml / tox.ini / external/。
- 任务规则：仅本地 review + UT，未执行平台编译/部署/功能测试/AB/CD，符合本轮 scope。

## 审查人判断
变更最小、聚焦、语义正确；无越界改动；回归测试具备缺陷捕获能力；fixture 黄金输出与词法器一致。
