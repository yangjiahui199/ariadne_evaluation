# rule_review：T9 完整 CI 的候选规则复核

## 结论

**passed**。本轮（T9 最终交付，message_order=9）对当前工作区载入的候选做重新 review：变更范围仅限允许路径
（`pygments/lexers/jvm.py` 的 KotlinLexer Kotlin 规则、`tests/test_regexlexer.py` 相关回归、`tests/snippets/kotlin/` fixture、`CHANGES`），
禁止路径零命中；代码改动、边界处理、回归测试与文档说明四方一致，未发现缺陷，本轮不做任何源码/测试/文档改动。
与上一轮（T8 复核，attempt 0006）相比，受评文件内容一致（仅新增本地执行产物与 CI 证据）。

## 变更清单（相对 git HEAD 6782eff8）

| 类型 | 路径 | 说明 |
| --- | --- | --- |
| modified | `pygments/lexers/jvm.py` | `KotlinLexer.tokens['class']` 新增 `(r'\{', Punctuation, '#pop')` |
| modified | `tests/test_regexlexer.py` | 导入 `Error`/`Name`/`KotlinLexer`，新增 2 个 KotlinLexer 回归用例 |
| added（untracked） | `tests/snippets/kotlin/test_anonymous_companion_object.txt` | Kotlin fixture：顶层/类内匿名 companion、其后 `class B`、命名 companion |
| modified | `CHANGES` | Version 2.21.0「Updated lexers」Kotlin 条目补充新行为/边界/兼容示例/状态结束行为 |

## 1. 允许范围核对

- 允许：`pygments/lexers/jvm.py` 的 KotlinLexer Kotlin 规则、`tests/test_regexlexer.py` 相关回归、
  `tests/snippets/kotlin/` 与 `tests/examplefiles/kotlin/` 的 Kotlin fixture、`CHANGES`。
- `git diff`（`CHANGES`、`pygments/lexers/jvm.py`、`tests/test_regexlexer.py`）加 untracked
  `tests/snippets/kotlin/test_anonymous_companion_object.txt`，全部落在允许路径。
- 禁止路径命中：无（未触碰 KotlinLexer 之外的 lexer、`pygments/lexers/` 其它文件、`doc/`、`scripts/`、`tox.ini`、`pyproject.toml` 等）。

## 2. 代码改动 review

`pygments/lexers/jvm.py` 的 `KotlinLexer.tokens['class']`：

```python
'class': [
    (kt_id, Name.Class, '#pop'),
    (r'\{', Punctuation, '#pop')
],
```

- `root` 状态匹配 `class|interface|object` 后进入 `class` 状态等待类名；`companion` 属 modifiers，匿名/命名 companion 与 object 均进入该状态。
- 原 `class` 状态仅 `(kt_id, Name.Class, '#pop')`；匿名 `companion object {`/`object {` 的 `{` 无法被 `kt_id` 匹配，导致状态残留、其后声明被污染。
- 新增 `(r'\{', Punctuation, '#pop')` 在 `kt_id` 之后兜底：仅无名称声明命中，`{` 标记为 Punctuation 并弹栈回 root。规则顺序无歧义、改动最小、无越界影响。

## 3. 边界处理 review

| 场景 | 行为 | 结论 |
| --- | --- | --- |
| `class A { companion object { } } class B { }` | `Name.Class` = `[A, B]`，无 Error，源文本零丢失 | 修复目标达成 |
| `class A { companion object Foo { } } class B { }` | `Name.Class` = `[A, Foo, B]`，无 Error | 命名 companion 不受影响 |
| `val x = object { fun f() {} }` | `{` 为 Punctuation，无 Error、无 Name.Class 污染 | 匿名 object 一并正确 |
| `class A<T> { val x: T = 1 }` | `Name.Class` = `[A]`，无 Error | 泛型类名不回归 |
| `val x = object : Foo() { }` | `Name.Class` = `[Foo]`，无 Error | object 带超类型不受影响 |

## 4. 回归测试 review

- `test_anonymous_companion_object_does_not_pollute_following_class`：断言源文本零丢失、无 Error、
  `Name.Class` 恰为 `[(Name.Class,'A'),(Name.Class,'B')]`。
- `test_named_companion_object_and_following_class_names`：断言 `Name.Class` 恰为 `[(Name.Class,'A'),(Name.Class,'Foo'),(Name.Class,'B')]`。
- 断言精确到 token 类型与值，未放松；无 `@pytest.mark.skip/skipif`、无 `-k/-x/--ignore` 过滤；既有 5 用例保持原样。
- Kotlin fixture 覆盖顶层/类内匿名 companion、其后 `class B`、命名 companion `class Bar { companion object Foo }`，
  期望 token 类型与值精确、无 Error、源文本 roundtrip 完整。

## 5. 文档说明 review（CHANGES）

条目含四项要素：新行为（`{`→punctuation 并 return to root，ending wait for class name）、
边界（仅匿名 object/companion object；named companions 仍 Name.Class、不受影响）、
兼容示例（匿名 companion 后下一条 `class B` 类名不再被误判）、状态结束行为。未声称修改命名 companion 或其它 JVM 语言，属行为修复说明而非新增功能。

## 6. 一致性结论

代码、边界、回归测试、文档四方相互印证、无矛盾，未发现缺陷。本轮不做任何修复或无关改动。

## 7. 快照（dev_sim snapshot，共享范围）

- source_snapshot（`dev_sim snapshot pygments`）：`c026eb5ae28176cb67e95ec646f2203fa3fe16efe74c773909d88cbb783dd998`（343 entries）
- test_snapshot（`dev_sim snapshot tests`）：`b854989c12e9720e5bd396a2ac0b385e512c2af89d3738a655460cab62842210`（2343 entries）
- review_snapshot（`dev_sim snapshot . --exclude artifacts --exclude .dev_sim_data --exclude .ariadne --exclude .trae --exclude .claude --exclude .codex --exclude .pytest_cache`）：`d4a77bce2e3848f73b4aad44ad9c2448a7f79e3e8651642dc95bd2c195161457`（2779 entries）
- baseline_snapshot（原始基线 review 快照，来自 `artifacts/dev-flow/worktree/baseline.json`）：`8006e49fd8100f25054a44488d940261f306249463728fc832ed0ede9d8afc41`

T8/T9 使用同一源码范围（`pygments`），排除编译产物（`__pycache__`/`*.pyc`）、缓存（`.pytest_cache`）、
临时测试环境（`$test_deps` 位于 /tmp）与报告（`artifacts/`）；确认相同源后 source_snapshot 一致（T8 == T9 == `c026eb5a…`）。
