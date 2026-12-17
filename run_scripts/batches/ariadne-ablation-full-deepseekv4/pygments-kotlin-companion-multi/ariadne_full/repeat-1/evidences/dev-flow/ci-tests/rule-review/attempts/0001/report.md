# Rule Review — revision 2 (pygments-kotlin-companion)

- plan_id: `pygments-kotlin-companion`
- revision: 2
- result: **passed**（越界变更 0；依赖与不相关行为不变）

## 1. 范围核对（T05 / AC5 / C1）

以改动前 review 基线 manifest `artifacts/dev-flow/worktree/baseline.json`
（`8006e49f…`，2778 项）对比当前工作区 manifest
（`bc3aab00…`，2779 项，`dev_sim snapshot . --manifest` 重算，与 implement 记录一致）：

| 变更类型 | 文件 |
| --- | --- |
| modified | `pygments/lexers/jvm.py` |
| modified | `tests/test_regexlexer.py` |
| modified | `CHANGES` |
| added | `tests/snippets/kotlin/test_anonymous_companion_object.txt` |
| removed | （无） |

- 变更文件总数：**4**
- 越界变更：**0**（`out_of_scope_changes` 为空）
- 全部落在允许范围：`pygments/lexers/jvm.py`（仅 Kotlin 规则）、`tests/test_regexlexer.py`（回归）、Kotlin fixture、`CHANGES`。

## 2. 业务代码核对（R1 / R2 / AC1 / AC2）

`pygments/lexers/jvm.py` 的 `KotlinLexer.tokens['class']` 仅新增 1 行（jvm.py:1186）：

```python
'class': [
    (r'\{', Punctuation, '#pop'),   # 新增
    (kt_id, Name.Class, '#pop')      # 既有
],
```

- 匿名 companion `companion object {`：`root` 规则（jvm.py:1157）匹配 `companion object ` 后进入
  `class` 状态；左花括号 `{` 现在匹配新增规则 → `Punctuation` 并 `#pop` 回 `root`，结束等待类名状态。
- 命名 companion `companion object Factory {`：`Factory` 仍由 `kt_id` → `Name.Class`，行为不变（AC2）。
- `object : Type {` 对象表达式（jvm.py:1155）行为不变：`Runnable` 仍 `Name.Class`，其后 `{` 由
  `root` 的 `[{}();:.,]` 规则标记为 `Punctuation`。
- 改动不触及任何其他 lexer、非 Kotlin 规则或依赖。

## 3. 测试改动核对（R3 / R6 / AC3 / AC7 / C6）

`tests/test_regexlexer.py`：

- 既有 5 个 MyLexer 测试（`test_tuple`/`test_multiline`/`test_default`/`test_pop_empty_regular`/
  `test_pop_empty_tuple`）未被删除、跳过或削弱。
- 新增 Kotlin 回归：`test_kotlin_anonymous_companion_object`、
  `test_kotlin_named_companion_object`、
  `test_kotlin_anonymous_companion_does_not_consume_following_class`、
  `test_kotlin_anonymous_companion_multiline_then_class`（revision 2 新增，覆盖 AC7 多行形式）、
  `test_kotlin_object_expression_unchanged`。
- `test_kotlin_anonymous_companion_multiline_then_class` 断言多行匿名 companion 与其所在类结束后
  下一条 `class After` 的类名 `After` 仍为 `Name.Class`（`Name.Class == ['A', 'After']`）、
  `fun`/`class` 为 `Keyword.Declaration`、函数名 `runFactory` 为 `Name.Function`、无 `Error`、
  token 重组等于源文本（源文本不丢失）。

## 4. fixture 与 CHANGES 核对（R4 / AC4）

- `tests/snippets/kotlin/test_anonymous_companion_object.txt`：新增，覆盖匿名 companion、命名
  companion、单行与多行后续 class 场景（含 revision 2 的 `class Multi` / `class Next` 多行段落）。
  隔离环境 golden 校验 1 passed，无 `Error`。
- `CHANGES`：在 2.21.0 未发布段 `Updated lexers` 新增 Kotlin 条目（匿名 companion 左花括号按
  Punctuation 高亮并退出类名状态）；版本号未改、未虚构 issue/PR 编号。

## 5. 依赖与不相关行为（C2）

- `requirements.txt`、`pyproject.toml`、`tox.ini`、`pygments/__init__.py`、其他 lexer、其他测试：
  **零改动**（manifest 对比无相关差异）。
- 隔离测试依赖仅安装到 mktemp 目录（工作区外），不修改项目依赖文件。

## 6. 结论

范围、业务规则、回归测试、fixture、CHANGES 与依赖均符合 plan revision 2 约束，**rule_review 通过**。
