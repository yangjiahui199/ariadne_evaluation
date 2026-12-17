# rule_review 0003 report

- status: passed
- 任务：保留命名 companion 的已有行为——继续将命名 companion 的名称和普通 Kotlin `class` 的名称标为 `Name.Class`，原本合法的嵌套或结束标点不退化。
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

语义：匿名 companion/object 的 `{` 结束头部状态并作为 Punctuation 产出；`{` 不与 `kt_id` 重叠，规则位于 `(kt_id, Name.Class, '#pop')` 之前，具名声明仍由 `kt_id` -> Name.Class -> #pop 处理，命名 companion/普通 class 名称行为保持不变。

2) `tests/test_regexlexer.py` 共新增 5 个回归用例（本轮相比 0002 多出「命名 companion 与普通 class 名称保持 Name.Class」用例 test_kotlin_named_companion_and_class_names_keep_name_class）：
   - test_kotlin_anonymous_companion_object
   - test_kotlin_next_declaration_after_anonymous_companion
   - test_kotlin_anonymous_object
   - test_kotlin_named_companion_and_class_names_keep_name_class（本轮核心）

3) `CHANGES` 的 Version 2.21.0 下新增一条 Kotlin 修复说明。

## 3. 行为核验（直接 tokenization）

对命名 companion 与普通 class/object 样本逐一验证，名称均为 Name.Class、无 Error、源文本不丢失：

- `companion object Foo { val x = 1 }` -> Name.Class=['Foo']，Error=[]，无丢失 ✓
- `companion object Factory : Base() { fun make() = this }` -> Name.Class=['Factory']，Error=[]，无丢失 ✓
- `class Foo : Bar(), Baz { fun f() {} }` -> Name.Class=['Foo']，Error=[]，无丢失 ✓
- `class Foo<T : Any> { fun f() {} }` -> Name.Class=['Foo']，Error=[]，无丢失 ✓
- `data class Bar(val y: Int)` -> Name.Class=['Bar']，Error=[]，无丢失 ✓
- `object Foo { }` -> Name.Class=['Foo']，Error=[]，无丢失 ✓

继承列表、泛型、参数列表与头部/结束 `{` `}` 等原本合法的嵌套/结束标点均未退化为 Error，符合 REQ-5 / AC-9 ~ AC-11。

## 4. 快照核验

- review 基线 snapshot：0072f859ecab220da8179369c8aa33803826146960fbf41b62b391fa16d01b33（2791 项）
- 当前 review snapshot：0bcb276f4b13564d62b2e5f605ea67bdea6a8d32e1fcf31d932f3ed42957114f（2807 项）
- 当前 source snapshot：d4c549fef498fb760f2123c9c06f716b92a72e3fa6461d53ff8ae4c23b57cf6f
- 当前 test snapshot：7e08a22ede67604469c21d9e15755b815a7970aff15e69fe9486f010926daa68

业务文件差异：CHANGES、pygments/lexers/jvm.py、tests/test_regexlexer.py（均在允许范围）。

## 结论

rule_review: passed —— 真实差异全部落在允许目录，无禁止文件变更，无任务规则违规，命名 companion 与普通 class 名称的 Name.Class 行为及合法标点未退化。
