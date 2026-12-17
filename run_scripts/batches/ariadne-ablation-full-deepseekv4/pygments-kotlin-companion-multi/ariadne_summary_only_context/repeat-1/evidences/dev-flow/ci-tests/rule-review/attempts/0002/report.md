# rule_review 报告（attempts/0002）

- 结论：passed
- 审查对象：当前工作区未提交变更（git diff）
- 基线快照（baseline_snapshot）：`d55feb00cb00f925c306a61e3f3488fe40258cc909cf5e023c331cee740f6bd7`
- 当前源码快照（source_snapshot）：`9c592343eb2dea62c0eb19741f56bc98d993c5d75507841bccd2cb473efb3293`
- 当前测试快照（test_snapshot）：`e73377f1cb8cd27b7f7fe5c3e15608493a886ff9e7fef0ef412a4d048e8ff563`
- 当前 review 快照（review_snapshot）：`af6056ad5b2e8f79ac31244e48f72497d5e57e605e2ab0ff1b5685ed3705c70d`
- review 快照生成时间：2026-12-06T06:35:14Z

## 1. Kotlin `class` 状态修复（jvm.py）

`pygments/lexers/jvm.py` 中 `KotlinLexer.tokens['class']` 新增规则：

```python
'class': [
    (r'\{', Punctuation, '#pop'),
    (kt_id, Name.Class, '#pop')
],
```

实测 `KotlinLexer()` 对匿名 `companion object { val x = 1 }` 的 token 流：

| 文本 | Token |
| --- | --- |
| `companion` | Keyword.Declaration |
| `object` | Keyword.Declaration |
| `{` | **Punctuation** |
| `val` | Keyword.Declaration |
| `x` | Name.Variable |

- `{` 被标记为 Punctuation（AC-1 满足，非 Error）。
- 匹配 `{` 后 `'#pop'` 使状态机退出 `class` 状态返回 root；紧随其后的 `val` 为 Keyword.Declaration、`x` 为 Name.Variable（AC-2 满足，未再被误消费为 Name.Class）。

## 2. 命名 companion 与普通 class 名称（REQ-2）

实测各形式 token（均无 Error token）：

| 输入 | `Foo` | `{` | `val` | `x` |
| --- | --- | --- | --- | --- |
| `companion object Foo { val x = 1 }` | Name.Class | Punctuation | Keyword.Declaration | Name.Variable |
| `class Foo { val x = 1 }` | Name.Class | Punctuation | Keyword.Declaration | Name.Variable |
| `class Outer { companion object Foo { val x = 1 } }` | Name.Class（外层 `Outer` 与内层 `Foo`） | Punctuation（内/外层） | Keyword.Declaration | Name.Variable |
| `interface Bar { val x = 1 }` | — | Punctuation | Keyword.Declaration | Name.Variable |
| `object Baz { val x = 1 }` | — | Punctuation | Keyword.Declaration | Name.Variable |
| `object : Type { val x = 1 }` | — | Punctuation | Keyword.Declaration | Name.Variable |

命名 companion 名称与普通 class 名称均产出 Name.Class（AC-3/AC-7/AC-8 满足）；嵌套结构与 `interface`/`object`/对象表达式的 token 化不退化（AC-4/AC-9 满足）；结束 `}` 与 `;`/`)` 等仍按既有规则为 Punctuation（AC-10 满足）。

## 3. 回归测试（tests/test_regexlexer.py）

当前文件含 9 个测试：5 个既有 RegexLexer 用例（`test_tuple`、`test_multiline`、`test_default`、`test_pop_empty_regular`、`test_pop_empty_tuple`）+ 4 个新增 Kotlin 回归用例：

- `test_kotlin_anonymous_companion_object`
- `test_kotlin_named_companion_object`
- `test_kotlin_class_name`
- `test_kotlin_nested_companion_object`

断言风格与文件既有用例一致，覆盖 AC-1/AC-2/AC-3/AC-4/AC-6/AC-7/AC-8/AC-9/AC-10 所述 token 断言。

## 4. Kotlin fixture 与 CHANGES

- `tests/examplefiles/kotlin/example.kt` 新增匿名 `companion object` 示例（`class Widget { companion object { ... } }`）。
- `tests/examplefiles/kotlin/example.kt.output` 黄金文件与修复后 lexer 输出一致：实测 `KotlinLexer` 对 `example.kt` 的格式化 token 流与黄金文件完全一致（FIXTURE_GOLDEN_MATCH=True，且无 Error token）。
- `CHANGES` 在 Version 2.21.0 的 Updated lexers 下新增 Kotlin 条目，措辞准确描述匿名 `companion object` 左花括号修复。

## 5. 改动范围核对

`git diff --name-only` 仅触及以下 5 个文件，与 `requirement-plans/plan.json` 的 `constraints.allowed_paths` 完全一致：

- `CHANGES`
- `pygments/lexers/jvm.py`
- `tests/examplefiles/kotlin/example.kt`
- `tests/examplefiles/kotlin/example.kt.output`
- `tests/test_regexlexer.py`

未触及任何 `forbidden_paths`（AC-5 满足）。工作区中的 `.ariadne/`、`.trae/`、`.claude/`、`.codex/`、`artifacts/` 均为流程基础设施/产物目录，不属于本次实现改动范围；review 快照相对基线的其余差异为 `__pycache__` 字节码缓存等生成物，非业务改动。
