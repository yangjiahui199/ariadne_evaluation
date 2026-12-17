# ci_test rule review — kotlin-anonymous-companion-object（round 0003）

时间：2026-11-28T10:52:47Z（UTC）
任务：保留命名 companion 的已有行为——继续将命名 companion 的名称和普通 Kotlin `class` 的名称标为 `Name.Class`，原本合法的嵌套或结束标点不退化。本轮仅 review + UT（tests/test_regexlexer.py），不执行模拟编译、部署、功能测试、AB、CD。

## 结论
passed。当前候选（含 REQ-1 匿名 companion 修复、REQ-2 后续声明不污染、REQ-3 命名 companion 行为保持）的完整业务代码/测试变更全部落在允许目录内，无禁止文件，任务规则与接受标准满足。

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

review_snapshot = db55d6a3a874f915574a93a5d84ce02ef88b84d84c4c050abc878e6111b22c19（entry_count 2842，与基线一致；差异仅来自上述 5 个业务文件的内容变化）。未修改 requirements.txt、pyproject.toml、tox.ini、external/ 或任何其他词法器；`__pycache__` 与 `.pytest_cache` 生成物已清理后再计算。

## 逐文件核查
1. pygments/lexers/jvm.py：仅 KotlinLexer 的 'class' 状态新增一行 `(r'\{', Punctuation, '#pop')`，位于 kt_id 规则之前。属 Kotlin 规则范围内，无其它词法器改动。
   - 匿名对象（`companion object {` 及裸 `object {`）由 root 规则进入 'class' 状态后，`{` 记为 Punctuation 并 `#pop` 回到 root，对象体正常分词（REQ-1）。
   - 具名声明 `class Foo {` / `object Foo {` / `interface Foo {` 的下一个字符是标识符而非 `{`，kt_id 规则不受影响，`Foo` 仍为 Name.Class；`object : Interface {` 由独立规则处理。命名 companion `companion object Factory { ... }` 中 `Factory` 走 kt_id 规则记为 Name.Class 并 #pop，随后 `{` 在 root 记为 Punctuation。REQ-3 无需再改 jvm.py，既有的 `{`->Punctuation+#pop 规则不会使合法嵌套/结束标点退化（REQ-1/REQ-3）。
2. tests/test_regexlexer.py：新增 import（Error, Keyword, Name, Punctuation）与 4 个回归测试：
   - `test_kotlin_anonymous_companion_object`（REQ-1/AC-3）
   - `test_kotlin_anonymous_companion_object_followed_by_class`（REQ-2/AC-9）
   - `test_kotlin_named_companion_object`（REQ-3/AC-12）：断言 `Factory` 为 Name.Class、`{`/`}` 为 Punctuation、无 Error、token 可重建源文本。
   - `test_kotlin_named_companion_object_nested_in_class`（REQ-3/AC-11/AC-12）：断言外层类名与嵌套命名 companion 名称均为 Name.Class、所有大括号为 Punctuation、无 Error、token 可重建源文本。
   - 捕获性验证：移除新增 `{` 规则后，匿名 companion 的 `{` 与类体产生 Error 且类体被误标 Name.Class；命名 companion 用例在旧有实现下亦可证明名称与标点不退化。
3. tests/examplefiles/kotlin/example.kt：新增匿名 companion（`class ContactService { companion object { ... } }`，其后紧跟 `class Country`）与命名 companion（`class CountryService { companion object Factory { ... } }`）示例，覆盖 REQ-2/REQ-3。
4. tests/examplefiles/kotlin/example.kt.output：黄金输出与词法器实际输出一致（含 `'Factory' Name.Class`、各处 `'{'`/`'}'` 为 Punctuation、无 Error）；黄金对比 `pytest -q tests/examplefiles/kotlin/example.kt` 通过（1 passed）。
5. CHANGES：在 Version 2.21.0 "Updated lexers" 列表、紧邻既有 Kotlin 条目之后新增条目（REQ-1/AC-5）。

## 独立行为核验（真实执行，非仅依赖测试）
用工作区候选直接分词（`from pygments.lexers.jvm import KotlinLexer`）验证：
- `companion object { fun foo() = 42 }`：`{` 为 Punctuation、`fun` 为 Keyword.Declaration、`foo` 为 Name.Function、无 Error。
- `companion object Factory { fun foo() = 42 }`：`Factory` 为 Name.Class、`{`/`}` 为 Punctuation、无 Error、roundtrip_ok=True。
- `class Outer { companion object Factory { ... } }`：`Outer` 与 `Factory` 均为 Name.Class、所有大括号为 Punctuation、无 Error、roundtrip_ok=True。
- 匿名 companion 所在类结束后紧跟 `class Country`：无 Error；`Country` 为 Name.Class；token 拼接与原输入逐字符一致（roundtrip_ok=True）。
与 REQ-1/REQ-2/REQ-3 接受标准相符。

## 规则门禁
- 允许目录/文件：通过（仅上述 5 个文件，0 新增 / 0 删除）。
- 禁止文件：无违规。
- 依赖不变：未修改 requirements.txt / pyproject.toml / tox.ini / external/。
- 任务规则：仅本地 review + UT（tests/test_regexlexer.py），未执行模拟编译/部署/功能测试/AB/CD，符合本轮 scope；无需人工确认。

## 审查人判断
变更最小、聚焦、语义正确；无越界改动；4 个 Kotlin 回归测试具备缺陷捕获能力；fixture 黄金输出与词法器一致；REQ-3 的“命名 companion 名称仍为 Name.Class、合法嵌套/结束标点不退化”已由测试与独立分词双重验证。
