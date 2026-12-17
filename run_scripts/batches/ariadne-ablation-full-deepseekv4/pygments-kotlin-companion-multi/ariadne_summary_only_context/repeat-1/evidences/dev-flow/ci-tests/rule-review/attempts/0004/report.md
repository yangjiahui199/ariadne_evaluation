# rule_review 报告（attempts/0004）

- 结论：passed（未发现缺陷；范围仅限本地 review 与单元测试，不新增功能或改动）
- 审查对象：本次 KotlinLexer companion object state 改动的完整工作区差异 `git diff HEAD`
- 生成时间：2026-12-06T17:14:57Z
- 变更文件（`git diff --name-only`）：`CHANGES`、`pygments/lexers/jvm.py`、`tests/examplefiles/kotlin/example.kt`、`tests/examplefiles/kotlin/example.kt.output`、`tests/test_regexlexer.py`（共 5 个，均在需求计划允许范围内）

## 1. 实际 diff 概览

```diff
 CHANGES                                     |  7 +++
 pygments/lexers/jvm.py                      |  1 +
 tests/examplefiles/kotlin/example.kt        |  8 ++-
 tests/examplefiles/kotlin/example.kt.output | 32 ++++++++++
 tests/test_regexlexer.py                    | 96 ++++++++++++++++++++++++++++-
 5 files changed, 142 insertions(+), 2 deletions(-)
```

`git diff --cached` 为空（全部为未暂存工作区改动）。未发现超出允许路径之外的文件被修改；`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/` 均为未跟踪的工具/证据目录，不属于业务代码变更。

## 2. 改动本身（`pygments/lexers/jvm.py`，TODO-1 / REQ-1）

`KotlinLexer.tokens['class']` 仅新增一条规则，置于既有 `(kt_id, Name.Class, '#pop')` 之前：

```diff
         'class': [
+            (r'\{', Punctuation, '#pop'),
             (kt_id, Name.Class, '#pop')
         ],
```

- 正确性：`class` 状态由 root 中 `((?:modifiers|fun)\s+)*(class|interface|object)(\s+)`（及对象表达式 `object\s+:\s+`）推入，原本只接受 `kt_id`。对匿名 `companion object { ... }`，消费 `companion object ` 后下一个字符是 `{`，`{` 不匹配 `kt_id`，旧逻辑会按默认错误路径标记为 `Error` 且状态仍停在 `class`，随后把 `val` 当作 `Name.Class`，造成后续 token 错乱。新增规则使 `{` 标记为 `Punctuation` 并 `#pop` 回 `root`，正文及后续声明按 `root` 正常解析。
- 规则顺序：`{` 不可能匹配 `kt_id`（`kt_name`/`kt_space_name` 均不含 `{`），顺序在功能上无歧义；置首可读且无害。
- pop 正确性：`#pop` 返回 `root`，`root` 中的 `}`、后续 `class Country(...)`、`fun ...` 等均可正常 token 化。已实测多种输入均无 `Error` token。

## 3. 边界（逐项实测，均无 `Error`，类型与预期一致）

| 场景 | 实测结果 | 判定 |
| --- | --- | --- |
| `companion object { val x = 1 }`（匿名，AC-1/2） | `{`=Punctuation，`val`=Keyword.Declaration，`x`=Name.Variable | 满足 |
| `companion object Foo { val x = 1 }`（命名，AC-3/7） | `Foo`=Name.Class，`{`/`}`=Punctuation | 不回归 |
| `class Foo { val x = 1 }`（AC-4/8） | `Foo`=Name.Class | 不回归 |
| `interface Bar { val x = 1 }`（AC-4） | `Bar`=Name.Class | 不回归 |
| `object Baz { val x = 1 }`（AC-4） | `Baz`=Name.Class | 不回归 |
| `object : Type { val x = 1 }`（AC-4） | `Type`=Name.Class | 不回归 |
| `class Outer { companion object Foo { val x = 1 } }`（AC-9/10） | `Outer`/`Foo`=Name.Class，`companion`/`object`/`val`=Keyword.Declaration，内/外层 `{`/`}`=Punctuation | 不退化 |
| 其他 JVM 语言 lexer | 改动仅落在 `KotlinLexer.tokens['class']`，未触碰 Java/Scala/Groovy 等 | 不修改 |

- 非阻塞观察：匿名对象表达式 `object { ... }`（如 `val x = object { ... }`）与匿名 companion 共用同一条 `object ` → `class` 状态路径，因此本次修复同样使其 `{` 由 `Error` 变为 `Punctuation`、正文正常解析（属顺带修正、严格有益）。`CHANGES` 中 "Only anonymous companion objects are affected" 表述未显式提及该匿名对象表达式场景，但该句针对的是命名/普通声明的行为不变，且需求（AC-18）即要求“仅匿名 companion object 受影响”的口径；此为次要的说明完备性观察，不构成缺陷，故本轮不改动。

## 4. 回归测试（`tests/test_regexlexer.py`，TODO-2/5/7）

- 新增 6 个 Kotlin 回归用例：`test_kotlin_anonymous_companion_object`、`test_kotlin_named_companion_object`、`test_kotlin_class_name`、`test_kotlin_nested_companion_object`、`test_kotlin_declarations_after_anonymous_companion_object`、`test_kotlin_declarations_after_named_companion_object`。
- 可检测性：`test_kotlin_anonymous_companion_object`（断言 `{`=Punctuation、`val`=Keyword.Declaration）与 `test_kotlin_declarations_after_anonymous_companion_object`（断言 `val`=Keyword.Declaration、无 Error）在无修复时会因 `{`=Error、`val`=Name.Class 而失败，能真实捕获该 bug；其余 4 个为命名 companion / 普通 class / 嵌套结构 / 后续声明的“行为不变”守卫。
- 导入新增：`KotlinLexer`、`Error`、`Keyword`、`Name`、`Number`、`Operator`、`Punctuation`；既有 `Text`、`Whitespace` 仍被既有 5 个用例使用，无多余或缺失。
- 未使用 `skip`/`xfail`/`--deselect`；既有 5 个 RegexLexer 用例断言体未被删改或弱化。

## 5. 示例与黄金文件（TODO-3）

- `tests/examplefiles/kotlin/example.kt` 末尾新增 `class Widget { companion object { ... } }`（类内匿名 companion object），覆盖修复路径。
- `tests/examplefiles/kotlin/example.kt.output` 同步新增对应 token 黄金输出。
- 一致性核验：以 `tests/conftest.py::LexerTestItem._prettyprint_tokens` 相同逻辑对 `example.kt` 生成实际输出，与 `example.kt.output` 逐字节比较 **MATCH: True**（396 行）。examplefile 用例 `allow_errors=False`，任何 Error token 均会失败，与本次修复一致。

## 6. 说明（CHANGES，TODO-4/8）

- 条目位于 Version 2.21.0 的 Kotlin 段落，行文风格与相邻条目一致。
- 覆盖：新行为（匿名 `companion object` 左花括号 `{` 标记为 `Punctuation`）、状态结束行为（匹配 `{` 后 pop 回 root、后续成员/声明不再被误当作类名）、边界（仅匿名 companion 受影响；命名 companion `Foo` 仍为类名、普通 `class`/`interface`/`object` 声明不变、其他 JVM 语言 lexer 不修改）、兼容性示例（`companion object Foo { ... }` 的 `Foo` 仍为类名）。
- 未声称修改命名 companion 或其他 JVM 语言，未引入新功能。

## 7. 结论

改动正确、最小且定位准确；边界与回归测试齐备；示例黄金文件与实际输出一致；`CHANGES` 说明与实现、测试一致。未发现缺陷，本轮不新增功能或改动。范围严格限定为本地 review 与单元测试，不执行编译、部署、功能测试、AB 或 CD。
