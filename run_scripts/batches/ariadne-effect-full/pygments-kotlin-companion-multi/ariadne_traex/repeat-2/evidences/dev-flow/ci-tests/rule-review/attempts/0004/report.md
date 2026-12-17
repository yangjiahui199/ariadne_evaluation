# rule_review 报告（attempt 0004）

## 结论

**无违规（no violations）**。本轮 implement 的变更仅限 `CHANGES` 文档：新增 7 行 Kotlin 条目，未新增功能代码、未改动依赖或其它 lexer。措辞只记录 Kotlin 匿名 companion（`companion object { ... }`）的状态结束行为，并明确声明不改变命名 companion 与其它 JVM 语言 lexer。

## 变更范围核对

| 检查项 | 结论 | 依据 |
| --- | --- | --- |
| 变更范围仅限 CHANGES 文档 | ✅ 通过 | `git diff -- CHANGES` 仅 +7 行（一条 Kotlin changelog 条目），无代码/依赖/其它 lexer 改动 |
| 措辞仅记录匿名 companion 状态结束行为 | ✅ 通过 | 条目只描述 `companion object { ... }`：`{` 标为 Punctuation、退出仍等待类名的对象头部状态、花括号后成员按 root 规则分词 |
| 未声称修改命名 companion | ✅ 通过 | 条目明确写 “does not change named companions (``companion object Named { ... }``)” |
| 未声称修改其它 JVM 语言 | ✅ 通过 | 条目明确写 “or other JVM language lexers” 不改动 |
| 未新增功能代码 | ✅ 通过 | 本轮 CHANGES 更新不含任何代码改动 |
| 未改动依赖/其它 lexer | ✅ 通过 | 无 `setup.py`/`pyproject.toml`/`requirements*`/`tox.ini` 等依赖声明改动，无其它 lexer 改动 |

## 措辞与代码行为一致性核对

条目所述行为与 `pygments/lexers/jvm.py` 中 `KotlinLexer.tokens['class']` 的实际规则一致：

```python
'class': [
    (r'\{', Punctuation, '#pop'),
    (kt_id, Name.Class, '#pop')
],
```

- `(r'\{', Punctuation, '#pop')` 位于 `(kt_id, Name.Class, '#pop')` **之前**：
  - 匿名 companion `companion object { ... }`：进入 `'class'` 状态后首字符为 `{`，命中该规则 → 标记 `Punctuation` 并 `#pop` 回 root，后续成员（如 `val x = 1`）由 root 规则正常分词，不再被误当作类名。与条目描述一致。
  - 命名 companion `companion object Named { ... }`：首字符为标识符 `N`，`{` 规则不匹配，仍走 `kt_id → Name.Class`，行为不变。与条目 “does not change named companions” 的声明一致。
- 该规则仅存在于 `KotlinLexer` 的 `'class'` 状态，不涉及其它 JVM 语言 lexer。与条目 “other JVM language lexers” 不受影响的声明一致。

## 记录

- git HEAD = `9513c4d36f05598cc863fe4f80505c61601fbd5b`
- 完整 CHANGES diff 存于 `changes.diff`。
- 工作区中的 `pygments/lexers/jvm.py`、`tests/test_regexlexer.py` 及 `tests/snippets/kotlin/*` fixture 为更早轮次已落地并经 review 的代码/回归改动，非本轮 CHANGES 说明更新引入；其 sha256 与更早 attempt 0003 记录一致（jvm.py=74bab50c…、test_regexlexer.py=06b8a4ed…），未被本轮改动。
- 未调用 dev_sim snapshot（仅 review + UT）。
