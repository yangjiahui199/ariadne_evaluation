# rule_review 0004 report

- status: passed
- 任务：新增本需求的自动化回归——为 `KotlinLexer companion object state` 补上可由 `PYTHONPATH=".":$test_deps python3 -m pytest -q tests/test_regexlexer.py` 实际发现并运行的回归，覆盖匿名、命名以及其后同一源文件的 Kotlin 声明。仅 review + UT。
- 允许范围：pygments/lexers/jvm.py（Kotlin 规则）、tests/test_regexlexer.py 相关回归、Kotlin fixture、CHANGES。

## 1. 允许范围核验

`git diff --name-only` 中已跟踪文件的真实改动仅 3 个，全部在允许范围内：

- CHANGES
- pygments/lexers/jvm.py
- tests/test_regexlexer.py

未修改 pyproject.toml、requirements.txt 及其他词法器/测试文件 —— 无禁止文件变更。未跟踪目录 .claude/、.code_flow/、.codex/、.trae/、artifacts/ 为平台 skill、编排与业务产物目录，非业务源码/测试变更。

## 2. 实际差异检查

1) `pygments/lexers/jvm.py` KotlinLexer 的 `class` 状态新增一行规则：

```python
'class': [
    (r'\{', Punctuation, '#pop'),
    (kt_id, Name.Class, '#pop')
],
```

语义：匿名 companion/object 的 `{` 结束头部状态并作为 Punctuation 产出；`{` 不与 `kt_id` 重叠，规则位于 `(kt_id, Name.Class, '#pop')` 之前，具名声明仍由 `kt_id` -> Name.Class -> #pop 处理，命名 companion/普通 class 名称行为保持不变。

2) `tests/test_regexlexer.py` 新增 4 个回归用例（在原 5 个用例之外，无 skip、无放宽断言）：

   - test_kotlin_anonymous_companion_object —— 匿名 companion：`{` 为 Punctuation、`val` 为 Keyword.Declaration、`x` 为 Name.Variable（覆盖 AC-1/AC-12）
   - test_kotlin_anonymous_object —— 匿名 object（覆盖 AC-2）
   - test_kotlin_named_companion_and_class_names_keep_name_class —— 命名 companion 与普通 class/object 名称保持 Name.Class，合法嵌套/结束标点不退化（覆盖 AC-9/AC-10/AC-11/AC-13）
   - test_kotlin_next_declaration_after_anonymous_companion —— 匿名 companion 之后同一源文件的下一条类声明类名不污染、源文本不丢失（覆盖 AC-7/AC-8）

3) `CHANGES` 的 Version 2.21.0 下新增一条 Kotlin 修复说明（覆盖 AC-4）。

## 3. 行为核验（直接 tokenization）

三类回归样本逐一验证：

- 匿名：`companion object { val x = 1 }` -> `{` 为 Punctuation、`val` 为 Keyword.Declaration，无 Error ✓
- 命名：`companion object Foo { val x = 1 }`、`companion object Factory : Base() { fun make() = this }`、`class Foo : Bar(), Baz { ... }`、`class Foo<T : Any> { ... }`、`data class Bar(val y: Int)`、`object Foo { }` 的名称均 Name.Class，无 Error，源文本不丢失 ✓
- 后续声明：`class Foo { companion object { val x = 1 } }` 后接 data class/object/interface/sealed class，后续类名均 Name.Class，无 Error，源文本不丢失 ✓

## 4. 快照核验

- review 基线 snapshot：0072f859ecab220da8179369c8aa33803826146960fbf41b62b391fa16d01b33
- 当前 review snapshot：0bcb276f4b13564d62b2e5f605ea67bdea6a8d32e1fcf31d932f3ed42957114f（2807 项，与实现记录一致）
- 当前 source snapshot：d4c549fef498fb760f2123c9c06f716b92a72e3fa6461d53ff8ae4c23b57cf6f
- 当前 test snapshot：7e08a22ede67604469c21d9e15755b815a7970aff15e69fe9486f010926daa68

## 结论

rule_review: passed —— 真实差异全部落在允许目录，无禁止文件变更，无任务规则违规，匿名/命名/后续声明的词法行为均符合需求，未放松断言、未跳过旧用例。
