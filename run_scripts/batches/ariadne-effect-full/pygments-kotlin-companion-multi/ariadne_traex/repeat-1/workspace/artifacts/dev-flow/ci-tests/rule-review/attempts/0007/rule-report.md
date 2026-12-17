# Rule Review — attempt 0007

## 结论

**no_violation**：完整 CI 阶段对当前已审核 `KotlinLexer companion object state` 候选重新 review，git diff 严格限定 5 个允许文件，无依赖/构建配置变更、无其它词法器/测试/fixture、无越界声明。

## 允许文件核对

`git diff --name-only`（跟踪变更）恰好 5 个文件，全部落在允许范围：

| 文件 | 允许口径 |
| --- | --- |
| `CHANGES` | 仅 KotlinLexer companion object state 说明 |
| `pygments/lexers/jvm.py` | 仅 KotlinLexer 的 Kotlin 规则 |
| `tests/test_regexlexer.py` | 三个 Kotlin 回归 |
| `tests/examplefiles/kotlin/example.kt` | Kotlin fixture 输入 |
| `tests/examplefiles/kotlin/example.kt.output` | Kotlin fixture golden |

- 无依赖/构建配置文件变更（`requirements.txt`、`pyproject.toml`、`tox.ini`、`setup.py` 等）。
- 无其它词法器、其它测试文件、其它 fixture。
- 未跟踪目录 `.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/` 为运行期/工具产物，不属交付变更。

## 规则逐项对照（pygments/lexers/jvm.py）

`KotlinLexer.tokens['class']` 当前为：

```python
'class': [
    # An anonymous ``object``/``companion object`` has no class name;
    # tokenize the opening brace as punctuation and leave this state so
    # the following tokens are not mistaken for a class name.
    (r'\{', Punctuation, '#pop'),
    (kt_id, Name.Class, '#pop')
],
```

| 验收项 | 核对结果 |
| --- | --- |
| 匿名 companion 左花括号 `{` → Punctuation 并退出等待类名状态、不期待类名 | 匿名时下一字符为 `{`，命中 `(r'\{', Punctuation, '#pop')` → Punctuation + #pop 回到 root，`{` 后的 `val` 不再被误判为 `Name.Class` ✓ |
| 命名 companion 名称与普通 class 名称为 `Name.Class` | 命名时 `Foo` 命中 `(kt_id, Name.Class, '#pop')` → `Name.Class`；普通 `class Greeter` 名称同样 `Name.Class` ✓ |
| companion 及所在类结束后下一条声明不被污染、无文本丢失 | 回归与 golden 均验证紧跟的 `class Address` 声明 token 正确、token 拼接 == 源文本 ✓ |

## 测试逐项对照（tests/test_regexlexer.py）

| 回归 | 断言要点 | 核对 |
| --- | --- | --- |
| `test_kotlin_anonymous_companion` | `{` → `Punctuation`；`val` → `Keyword.Declaration`（不期待类名） | ✓ |
| `test_kotlin_named_companion_and_class_names` | `Greeter`/`Foo`/`Address` → `Name.Class`；`{ } ( ) , :` → `Punctuation`；拼接 == 源文本 | ✓ |
| `test_kotlin_next_class_after_anonymous_companion` | `class` → `Keyword.Declaration`、`Address` → `Name.Class` 不被污染；拼接 == 源文本 | ✓ |

无 skip/xfail、无断言放松、无真实外部服务。

## fixture 对照（example.kt / example.kt.output）

- `example.kt` 追加：`class Person { companion object { ... } }`、`class Address(...)`、`class Greeter { companion object Foo { ... } }`。
- `example.kt.output` 对应 golden：`{` 为 Punctuation、`Address`/`Foo`/`Greeter` 为 Name.Class，与 lexer 实际输出一致，token 拼接 == 输入（无文本丢失）。

## CHANGES 对照

新增 7 行说明逐条准确：记录匿名 companion 左花括号 `{` → Punctuation 并 leave the state that waits for a class name；明确 only affects anonymous companions；命名 companion（`companion object Foo {`）与普通 Kotlin class 名称仍 `Name.Class`；其它 JVM 语言词法器 unchanged。无越界声明。

## 快照与一致性

- source_snapshot：`f514f2e7...`（pygments 范围排除全部 `__pycache__`，343 项，本轮重新计算，与上一轮通过记录一致）
- test_snapshot：`eb493ab3...`（tests 范围排除 `__pycache__`，2342 项，本轮重新计算，与上一轮通过记录一致）
- baseline_snapshot：`8006e49f...`（git HEAD 902789ba 的 review 范围基线，原始状态，未改动）
- review_snapshot：`10dce445...`（当前 review 范围 '.' 的哈希）

## 结论

no_violation：累计交付在允许文件内、逐项符合验收口径，本轮未制造任何代码/测试/文档改动。
