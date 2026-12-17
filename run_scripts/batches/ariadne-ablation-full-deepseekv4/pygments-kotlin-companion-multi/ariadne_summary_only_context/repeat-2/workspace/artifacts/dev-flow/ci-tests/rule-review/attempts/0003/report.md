# rule_review：Kotlin 匿名 companion object 左花括号修复（review + unit_test scope）

## 结论

passed。当前工作树实际变更仅涉及允许路径，无越界改动。命名 companion 名称与普通 Kotlin class 名称均被标记为 `Name.Class`；原有合法嵌套结构/结束标点识别不退化；fixture 源文本零丢失、无 Error token。

## 变更清单（git diff 逐文件核对）

| 类型 | 路径 | 说明 |
| --- | --- | --- |
| modified | `CHANGES` | Version 2.21.0「Updated lexers」新增 4 行 Kotlin 条目 |
| modified | `pygments/lexers/jvm.py` | 仅 `KotlinLexer.tokens['class']` 状态，+1 行 |
| modified | `tests/test_regexlexer.py` | 头部 import 扩展 + 新增 1 个回归用例（+11 行净变化） |
| added | `tests/snippets/kotlin/test_anonymous_companion_object.txt` | Kotlin inline fixture |

禁止路径命中：无。jvm.py 其它 lexer、`pygments/lexers/` 其它文件、`tests/` 其它测试均未改动。

## 逐文件 review

### 1. pygments/lexers/jvm.py（`class` 状态，行 1185–1188）

```python
'class': [
    (kt_id, Name.Class, '#pop'),
    (r'\{', Punctuation, '#pop')
],
```

- 触发路径：`root` 的声明规则（行 1157 `((?:(?:modifiers|fun)\s+)*)(class|interface|object)(\s+)`）匹配到 `object ` 后进入 `class` 状态；`companion` 在 `modifiers` 组内被标为 `Keyword.Declaration`。对象表达式 `object : T {`（行 1155）同样进入 `class` 状态。
- 修复前：匿名 `companion object {` / `object {` 进入 `class` 状态后，下一字符 `{` 无法匹配唯一规则 `kt_id`（`kt_name` 以 `@?[_` 或 Unicode 字母/Nl 开头，不含 `{`），于是 `{` 产生 Error 且不弹栈，后续 `fun`/成员名被误判为 `Name.Class`。
- 修复后：新增 `(r'\{', Punctuation, '#pop')` 将 `{` 标为 `Punctuation` 并 `#pop` 回 `root`，消除状态残留。
- 命名伴生 `companion object Foo {` 与普通 `class Foo {`：`class` 状态先命中 `kt_id`（`Foo` → `Name.Class`）并 `#pop`，`{` 规则不会误触；`{` 在 `root` 中照旧为 `Punctuation`。行为不回归。
- 规则顺序正确：`kt_id` 优先，`\{` 兜底；`{` 不可能匹配 `kt_id`（反引号标识符字符集不含 `{`/`}`）。
- 源文本完整性：该规则输出 `{` 单字符，不丢弃、不吞并字符。

### 2. tests/test_regexlexer.py（新增回归）

- import 由 `Text, Whitespace` 扩展为 `Error, Name, Text, Whitespace`，并新增 `from pygments.lexers.jvm import KotlinLexer`，均为本回归所需。
- 新增 `test_anonymous_companion_object_does_not_pollute_following_class`（行 69–79）：输入 `'class A { companion object { } } class B { }'`，断言（1）token 值拼接 == 输入（零丢失）、（2）无 Error token、（3）`Name.Class` 恰为 `[A, B]`。
- 既有 5 个用例未改动。

### 3. tests/snippets/kotlin/test_anonymous_companion_object.txt（新增 fixture）

- inline 格式，由 `tests/snippets/conftest.py` 的 `LexerInlineTestItem` 收集，lexer 别名取目录名 `kotlin`。
- 覆盖：顶层匿名 `companion object { ... }`、`class A { companion object { ... } }`、紧随其后的 `class B { ... }`、命名伴生 `class Bar { companion object Foo { ... } }`。
- 关键断言：`Foo`/`A`/`B`/`Bar` → `Name.Class`；`{`/`}` → `Punctuation`；全文无 Error。

### 4. CHANGES

- 紧跟 Kotlin nullable 条目（#2964）之后新增一条，措辞与代码改动一致，仅追加 4 行、无删除。

## 实测证据（本地直接调用 KotlinLexer）

| 输入片段 | Name.Class | Error 数 | roundtrip |
| --- | --- | --- | --- |
| `class A { companion object { } } class B { }` | A, B | 0 | True |
| `class Bar { companion object Foo { fun baz() = "qux" } }` | Bar, Foo | 0 | True |
| `fun f() = object { val x = 1 }` | （无） | 0 | True |
| `val x = object : Runnable { override fun run() {} }` | Runnable | 0 | True |
| `companion object { val name = "world" }` | （无） | 0 | True |

- 全部 10 个 `tests/snippets/kotlin/test_*.txt` golden 与当前 lexer 输出逐一比对：全部一致（含新增 fixture 与既有 9 个），证明既有嵌套结构/结束标点识别不退化。

## 快照（dev_sim snapshot，sha256）

- source_snapshot（`pygments/lexers/jvm.py` + `CHANGES`）：`42b9339201ffbc494e14a47a2b97dc89dc8e16854612f822af3be2ffbe9656df`
- test_snapshot（`tests/test_regexlexer.py` + `tests/snippets/kotlin`）：`7da5861cf6aa72f598de2e0eec95d4c8c8f4fb274f0584db934037da0e863681`
- review_snapshot（4 个变更路径）：`9d593e4a34e6c301b208f586373cb2883a3b9f7e351d91cf1ea14a98bd0b7c9c`
- baseline_review_snapshot（3 个 modified 文件在 HEAD 的内容；fixture 为新增）：`06bc3eb216ce5cc29ec417a7b0524ff9019620d36beb0541ef525fd628fcfd51`
