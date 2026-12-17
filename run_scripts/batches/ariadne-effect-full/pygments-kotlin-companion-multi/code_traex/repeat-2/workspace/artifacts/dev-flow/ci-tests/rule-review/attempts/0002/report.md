# rule_review 0002 report

- status: passed
- 任务：验证「后续样式与下一条声明」——匿名 companion 与所在类结束后，下一条类声明的类名标记不被污染；源文本不丢失。
- 允许范围：pygments/lexers/jvm.py（Kotlin 规则）、tests/test_regexlexer.py 相关回归、Kotlin fixture、CHANGES。

## 1. 允许范围核验

`git status --porcelain` 中已跟踪文件的真实改动仅 3 个，全部在允许范围内：

- M CHANGES
- M pygments/lexers/jvm.py
- M tests/test_regexlexer.py

未修改 pyproject.toml、requirements.txt 及其他词法器/测试文件 —— 无禁止文件变更。
未跟踪目录 .claude/、.code_flow/、.codex/、.trae/、artifacts/ 为平台 skill、编排与业务产物目录，非业务源码/测试变更。

## 2. 实际差异检查

1) `pygments/lexers/jvm.py` KotlinLexer 的 `class` 状态新增一行规则：

```python
'class': [
    (r'\{', Punctuation, '#pop'),
    (kt_id, Name.Class, '#pop')
],
```

语义：当 class/interface/object 关键字后进入 `class` 头部状态，遇到匿名对象体的 `{` 时产出 Punctuation 并 `#pop` 回到 root，使对象体中的 `val`/`fun` 等在 root 状态下正常识别。`{` 不与标识符模式 `kt_id` 重叠，且该规则位于 `(kt_id, Name.Class, '#pop')` 之前，顺序无歧义；具名声明（类名先出现）仍由 `kt_id` -> Name.Class -> #pop 处理，无回归。

2) `tests/test_regexlexer.py` 新增三个回归用例（本轮相比 0001 多出「下一条声明」用例）：
   - test_kotlin_anonymous_companion_object：`companion object { val x = 1 }`
   - test_kotlin_next_declaration_after_anonymous_companion：匿名 companion 所在类结束后，后续 data class / object / interface / sealed class 类名均为 Name.Class、无 Error、源文本不丢失（本轮核心）
   - test_kotlin_anonymous_object：`object { fun f() {} }`

3) `CHANGES` 的 Version 2.21.0 下新增一条 Kotlin 修复说明。

## 3. 行为核验（直接 tokenization）

- `class Foo { companion object { val x = 1 } }` 后接 `data class Bar(...)` / `object Baz { }` / `interface Qux { ... }` / `sealed class Quux`：
  Name.Class tokens = ['Bar', 'Baz', 'Foo', 'Quux', 'Qux']，无 Error token，
  非空白字符按序重建与原文完全一致（源文本不丢失）✓
- `companion object { val x = 1 }`：`{` -> Punctuation，`val` -> Keyword.Declaration ✓
- `object { fun f() {} }`：`{` -> Punctuation，`fun` -> Keyword.Declaration ✓
- `object Countries` / `object : Base { }`（具名对象与对象表达式）无回归 ✓

## 4. 快照核验

- review 基线 snapshot：0072f859ecab220da8179369c8aa33803826146960fbf41b62b391fa16d01b33（2791 项）
- 当前 review snapshot：2376124daab55fcfea5bdfc5ae22d26ad2c33196b964485ccc5e193db495055a（2807 项）
- 业务文件差异：CHANGES、pygments/lexers/jvm.py、tests/test_regexlexer.py（均在允许范围）

## 结论

rule_review: passed —— 真实差异全部落在允许目录，无禁止文件变更，无任务规则违规。
