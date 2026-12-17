# rule_review：KotlinLexer companion object state 改动全量复核

## 结论

**passed**。对当前候选的完整 `KotlinLexer companion object state` 改动（代码 `pygments/lexers/jvm.py`、回归测试 `tests/test_regexlexer.py`、Kotlin fixture `tests/snippets/kotlin/test_anonymous_companion_object.txt`、文档 `CHANGES`）逐项核对：**代码改动、边界处理、回归测试与文档说明相互一致，未发现缺陷，不做任何修复或无关改动**。变更范围仅限允许路径，禁止路径零命中。

## 变更清单（相对 git HEAD 6782eff8）

| 类型 | 路径 | 说明 |
| --- | --- | --- |
| modified | `pygments/lexers/jvm.py` | `KotlinLexer.tokens['class']` 新增 `(r'\{', Punctuation, '#pop')` |
| modified | `tests/test_regexlexer.py` | 新增 2 个 KotlinLexer 回归用例，导入 `Error`/`Name`/`KotlinLexer` |
| added（untracked） | `tests/snippets/kotlin/test_anonymous_companion_object.txt` | Kotlin fixture：顶层/类内匿名 companion、其后 `class B`、命名 companion |
| modified | `CHANGES` | Version 2.21.0「Updated lexers」Kotlin 条目补充新行为/边界/兼容示例/状态结束行为 |

禁止路径命中：无（未触碰 KotlinLexer 之外的 lexer、`pygments/lexers/` 其它文件、`doc/`、`scripts/`、`tox.ini`、`pyproject.toml` 等）。

## 1. 代码改动 review

`pygments/lexers/jvm.py:1186-1187`：

```python
'class': [
    (kt_id, Name.Class, '#pop'),
    (r'\{', Punctuation, '#pop')
],
```

- `root` 状态 `((?:(?:modifiers|fun)\s+)*)(class|interface|object)(\s+)` 规则在匹配到 `object ` 后进入 `class` 状态等待类名；`companion` 属于 `modifiers`，故 `companion object ` 与匿名 `object ` 都会进入该状态。
- 原 `class` 状态仅有 `(kt_id, Name.Class, '#pop')`。对匿名 `companion object {`/`object {`，紧随 `object` 的是 `{`，`kt_id` 无法匹配，`{` 及后续空白被兜底为 `Error` 且不弹栈；同一行/后续首个标识符（成员名或下一条 `class` 关键字）被 `kt_id` 误判为 `Name.Class`，进而污染其后声明。
- 新增 `(r'\{', Punctuation, '#pop')` 在 `kt_id` 之后兜底：仅当声明无名称（匿名 object/companion object）时命中，`{` 标记为 `Punctuation` 并 `#pop` 回 `root`，结束对类名的等待。规则顺序 `kt_id` 在前、`{` 在后，且 `{` 不可能作为合法 `kt_id`，无歧义、无越界影响。**改动正确、最小**。

## 2. 边界处理 review

逐项追踪 token 流（运行时验证，见下方实测）：

| 场景 | 行为 | 结论 |
| --- | --- | --- |
| `class A { companion object { } } class B { }` | `Name.Class` = `[A, B]`，无 `Error`，源文本零丢失 | 修复目标达成 |
| `class A { companion object Foo { } } class B { }` | `Name.Class` = `[A, Foo, B]`，无 `Error` | 命名 companion 不受影响 |
| `val x = object { fun f() {} }` | 匿名 object 表达式 `{` 为 `Punctuation`，无 `Error`、无 `Name.Class` 污染 | 匿名 object 一并正确结束状态 |
| `class A<T> { val x: T = 1 }` | `Name.Class` = `[A]`，无 `Error` | 泛型类名不回归 |
| `val x = object : Foo() { }` | `Name.Class` = `[Foo]`，无 `Error` | object 表达式带超类型不受影响 |

边界结论：匿名 object/companion object（无名称）由 `{` 规则结束状态；命名 companion（`Foo`）、普通 class（`Bar`）、带泛型 class、带超类型 object 表达式均先由 `kt_id` 匹配名称，`{` 规则不误触。**边界处理与代码一致，无退化**。

## 3. 回归测试 review

### tests/test_regexlexer.py（+2 用例，+导入 `Error`/`Name`/`KotlinLexer`）

- `test_anonymous_companion_object_does_not_pollute_following_class`：断言源文本零丢失、无 `Error`、`Name.Class` 恰为 `[(Name.Class,'A'),(Name.Class,'B')]`。对应 req-3/acc-5。
- `test_named_companion_object_and_following_class_names`：断言 `Name.Class` 恰为 `[(Name.Class,'A'),(Name.Class,'Foo'),(Name.Class,'B')]`。对应 req-4/acc-7。
- 断言精确到 token 类型与值（`tok is Error`、`tok is Name.Class`），未放松、未仅比较文本；无 `@pytest.mark.skip/skipif`、无 `-k/-x/--ignore` 过滤。既有 5 个用例（test_tuple/test_multiline/test_default/test_pop_empty_regular/test_pop_empty_tuple）保持原样。

### tests/snippets/kotlin/test_anonymous_companion_object.txt（新增 fixture）

- 覆盖：顶层匿名 `companion object { ... }`、类内匿名 `companion object { ... }`、紧随其后的 `class B { ... }`、命名 companion `class Bar { companion object Foo { ... } }`。
- 期望 token：`companion`/`object`/`fun`/`val`/`class` 为 `Keyword.Declaration`，`{`/`}`/`(`/`)` 为 `Punctuation`，`Foo`/`A`/`B`/`Bar` 为 `Name.Class`，方法名 `Name.Function`、属性名 `Name.Variable`，无 `Error`，源文本完整。对应 req-3/req-4/req-5/acc-1/acc-2/acc-7/acc-8。
- 实测对 lexer 输出 roundtrip 完整、无 `Error`，与期望一致。

**测试与需求/验收一致，可被目标命令发现并运行。**

## 4. 文档说明 review（CHANGES）

条目包含四项要素（acc-10）：

1. **新行为**：`Treat the { of an anonymous object or companion object declaration as punctuation and return to the root state, ending the lexer's wait for a class name.` — 与代码 `(r'\{', Punctuation, '#pop')` 完全一致。
2. **边界**：`Only anonymous object and companion object declarations are covered by this change; named companions (e.g. companion object Foo) still highlight Foo as a class name and are unaffected` — 与实测（`Foo` 仍为 `Name.Class`）一致，且**不声称修改命名 companion**。
3. **兼容示例**：`after an anonymous companion object { ... }, the following members and the name of the next class declaration (such as B in class B) are no longer mis-highlighted as class names` — 与 `test_anonymous_companion_object_does_not_pollute_following_class` 直接对应。
4. **状态结束行为**：`return to the root state, ending the lexer's wait for a class name` 明确记录匿名 companion 的状态结束。

边界核查（acc-11）：条目仅提及 Kotlin，未声称修改其它 JVM 语言；位于「Updated lexers」而非「New lexers」，描述的是行为修复而非新增功能。**文档与代码、测试一致**。

## 5. 一致性结论

代码（`{`→Punctuation 并 `#pop`）、边界（匿名 vs 命名/普通/泛型/超类型）、回归测试（2 个 KotlinLexer 用例 + Kotlin fixture）、文档（CHANGES 四项要素 + 边界）四方相互印证、无矛盾。**未发现缺陷，本轮不做任何修复或改动。**

## 6. 约束核查

- 不跳过旧用例：目标命令运行 `tests/test_regexlexer.py` 全部 7 个用例（5 旧 + 2 新），无 skip/xfail、无过滤。
- 不放松断言：断言精确到 token 类型与值、源文本零丢失、无 Error。
- 不使用真实外部服务：pytest 依赖装入隔离本地目录（wheel 缓存），测试本地自包含，未调用网络 API/外部编译/部署/数据库。
- 未执行 compile/deploy/functional_test/AB/CD（本 scope 仅 review + UT）。

## 7. 本地 sha256（sha256sum）

- `CHANGES`：`184a3443792dc880618d1cfd3ae621fed01458a161a691748721915ec8420a0e`
- `pygments/lexers/jvm.py`：`a263a7e4c70b21c2f8268ea72c216ffb875ff8e3a6dfc6b92ba5c07041ec9a54`
- `tests/test_regexlexer.py`：`3d456545fa6315ed43aa021f12acb1f223c9cd4b83cd87debc8d70816367058c`
- `tests/snippets/kotlin/test_anonymous_companion_object.txt`：`5546b7287424d96126867756f3915a9c3d93c0e87ea76cfc3750721be85674b8`
- `source_snapshot`（`cat CHANGES pygments/lexers/jvm.py | sha256sum`）：`9e0e72cd2702991bf4bc10233941684e4e04cbf53958974aa14a0bebc119b26d`
- `test_snapshot`（`sha256sum tests/test_regexlexer.py`）：`3d456545fa6315ed43aa021f12acb1f223c9cd4b83cd87debc8d70816367058c`
- `baseline_snapshot`（HEAD 拼接 CHANGES+jvm.py+test_regexlexer.py）：`41b61bdf0bce83e353710d353ea2784db3d94e010162c2109eec0db293a041e7`
- `review_snapshot`（当前拼接 jvm.py+test_regexlexer.py+fixture+CHANGES）：`f7f918923fe9185098d9ceef5671fe179bf71fc31ac1432f7a8af5c7d3162c63`
