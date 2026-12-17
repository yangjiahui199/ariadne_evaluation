# rule_review：Kotlin 匿名 companion object 左花括号修复（当前实现，含 test_regexlexer.py 回归）

## 结论

passed。当前工作树的实际变更仅涉及允许路径，未触及任何禁止路径；修复逻辑正确，无越界改动，无源文本丢失风险。本轮范围仅为 rule_review + unit_test。

## 变更清单（当前 git diff 逐文件）

| 类型 | 路径 | 是否允许 | 说明 |
| --- | --- | --- | --- |
| modified | `CHANGES` | 允许 | Version 2.21.0『Updated lexers』新增 Kotlin 条目 |
| modified | `pygments/lexers/jvm.py` | 允许 | 仅 KotlinLexer 的 `class` 状态 |
| modified | `tests/test_regexlexer.py` | 允许 | 与本修复相关的 KotlinLexer 回归用例 |
| added | `tests/snippets/kotlin/test_anonymous_companion_object.txt` | 允许 | Kotlin inline fixture |

禁止路径命中：无。

## 逐文件逐行 review

### 1. pygments/lexers/jvm.py（行 1185–1188）

变更前：

```python
'class': [
    (kt_id, Name.Class, '#pop')
],
```

变更后：

```python
'class': [
    (kt_id, Name.Class, '#pop'),
    (r'\{', Punctuation, '#pop')
],
```

- 该改动位于 `KotlinLexer.tokens['class']` 内（jvm.py 行 1185–1188），未触碰 jvm.py 中其它 lexer，满足禁止路径约束（仅 Kotlin 规则）。
- 触发路径：`root` 状态的声明规则（行 1157 `((?:(?:modifiers|fun)\s+)*)(class|interface|object)(\s+)`）匹配到 `object ` 后进入 `class` 状态；`companion` 走 `modifiers` 组被标记为 `Keyword.Declaration`。对象表达式 `object : T {`（行 1155）同样进入 `class` 状态。
- 对匿名 `companion object {` / `object {`，`class` 状态的下一个字符是 `{`，原规则 `kt_id` 无法匹配（`kt_name` 以 `@?[_` 或 Unicode 字母/Nl 开头，不含 `{`），导致 `{` 成为 Error 且不弹栈，后续标识符被误判为 `Name.Class`。新增 `(r'\{', Punctuation, '#pop')` 使 `{` 标为 `Punctuation` 并 `#pop` 回 `root`，消除状态残留。
- 对命名伴生对象 `companion object Foo {` 与普通 `class Foo {`：`class` 状态先匹配 `kt_id`（`Foo` → Name.Class）并 `#pop`，因此 `{` 规则不会被误触；`{` 在 `root` 中照旧标为 `Punctuation`。行为不回归。
- 规则顺序正确：`kt_id` 优先，`\{` 兜底，二者互斥（`{` 不可能匹配 `kt_id`）。
- 源文本完整性：该规则输出 `{` 单字符（Punctuation），不丢弃、不吞并字符；`get_tokens_unprocessed` 仍逐字符产出。

### 2. tests/test_regexlexer.py（新增回归）

- 头部 import 由 `from pygments.token import Text, Whitespace` 扩展为 `Error, Name, Text, Whitespace`，并新增 `from pygments.lexers.jvm import KotlinLexer`（行 11–13）。均为本回归所需，未改动其它逻辑。
- 新增用例 `test_anonymous_companion_object_does_not_pollute_following_class`（行 69–79）：
  - `text = 'class A { companion object { } } class B { }'`，覆盖「匿名 companion 对象 + 其后下一条类声明」的嵌套场景。
  - 断言 1：`''.join(value ...) == text` —— 源文本零丢失。
  - 断言 2：无 `Error` token —— 状态无残留。
  - 断言 3：`Name.Class` 恰为 `[A, B]` —— 下一条类声明的类名 `B` 不被污染。
- 既有 5 个用例（test_tuple / test_multiline / test_default / test_pop_empty_regular / test_pop_empty_tuple）未做任何改动，无越界。
- 本文件仅新增与本修复相关的回归，符合「tests/test_regexlexer.py 中与本修复相关的回归用例」允许范围。

### 3. tests/snippets/kotlin/test_anonymous_companion_object.txt（新增 fixture）

- 采用 inline 格式（`---input---` / `---tokens---`），由 `tests/snippets/conftest.py` 的 `LexerInlineTestItem` 自动收集，lexer 别名取目录名 `kotlin`。
- 覆盖三层场景：顶层匿名 `companion object { ... }`、`class A { companion object { ... } }`、紧随其后的 `class B { ... }`。
- 关键断言：`{` → Punctuation；`fun` → Keyword.Declaration、`greet` → Name.Function；`val` → Keyword.Declaration、`name` → Name.Variable；`class` → Keyword.Declaration、`A`/`B` → Name.Class；全文无 Error。
- 本地校验（直接调用 KotlinLexer，复刻 conftest 解析逻辑）：
  - `roundtrip_ok = True`（token 值拼接 == 预处理后的输入，源文本无丢失）；
  - `errors = []`（无 Error token）；
  - `golden_matches = True`（fixture 的 `---tokens---` 与当前 lexer 输出完全一致）。
- 与需求 req-1/req-2/req-3、验收 acc-1/acc-2/acc-5 一致。

### 4. CHANGES（Version 2.21.0『Updated lexers』）

- 紧跟既有 Kotlin nullable 条目（#2964）之后，新增一条：

  > Kotlin: Treat the ``{`` of an anonymous ``object`` or ``companion object`` declaration as punctuation and return to the root state, so the following members and the name of the next class declaration are no longer mis-highlighted as class names

- 位置、措辞与代码改动一致，仅追加 4 行，无删除。

## 规则 / 范围合规

- 允许路径全部命中：`pygments/lexers/jvm.py`（Kotlin 规则）、`tests/test_regexlexer.py`（相关回归）、`tests/snippets/kotlin/`、`CHANGES`。
- 禁止路径无一命中：jvm.py 其它 lexer、`pygments/lexers/` 其它文件、`pygments/` 其它源码、`tests/` 其它测试与 fixture、`doc/`、`scripts/`、`tox.ini`、`pyproject.toml` 等均未改动。
- AB/CD 未要求（`ab_required=false`、`cd_required=false`），未生成 AB/CD TODO。

## 快照

- baseline_review_snapshot：`8006e49fd8100f25054a44488d940261f306249463728fc832ed0ede9d8afc41`
- review_snapshot：`77894ed358b83e2e2e15ba843ea6a404a045254932823cbbfbc40cf63501a5e6`
- source_snapshot：`c026eb5ae28176cb67e95ec646f2203fa3fe16efe74c773909d88cbb783dd998`
