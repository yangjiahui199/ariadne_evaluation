# Rule Review — revision 3 (pygments-kotlin-companion)

- plan_id: `pygments-kotlin-companion`
- revision: 3（turn seq 4：保留命名 companion 既有行为）
- result: **passed**（越界变更 0；依赖与不相关行为不变）

## 1. 范围核对（T05 / AC5 / C1）

以改动前 review 基线 manifest `artifacts/dev-flow/worktree/baseline.json`
（`8006e49f…`，2778 项）对比当前工作区 manifest
（`a959194e…`，2779 项，`dev_sim snapshot . --manifest --json` 重算，与 implement 记录一致）：

| 变更类型 | 文件 |
| --- | --- |
| modified | `pygments/lexers/jvm.py` |
| modified | `tests/test_regexlexer.py` |
| modified | `CHANGES` |
| added | `tests/snippets/kotlin/test_anonymous_companion_object.txt` |
| removed | （无） |

- 变更文件总数：**4**
- 越界变更：**0**（`out_of_scope_changes` 为空，`out_of_scope_count=0`）
- 全部落在允许范围：`pygments/lexers/jvm.py`（仅 Kotlin 规则）、`tests/test_regexlexer.py`（回归）、Kotlin fixture、`CHANGES`。
- 快照：`source_snapshot=1ba1fb4792…`、`test_snapshot=970fcd8f73…`、`review_snapshot=a959194eb4…`，均与 `artifacts/dev-flow/implementations/implementation.json`（revision 3）一致。

## 2. 业务代码核对（R1 / R2 / R7 / AC1 / AC2 / AC8 / AC9）

`pygments/lexers/jvm.py` 的 `KotlinLexer.tokens['class']`（jvm.py:1185-1188）：

```python
'class': [
    (r'\{', Punctuation, '#pop'),   # 匿名 companion 左花括号：Punctuation + 退出等待类名状态
    (kt_id, Name.Class, '#pop')      # 命名 companion 名称 / 普通 class 名称：Name.Class
],
```

- 匿名 companion `companion object {`：`root` 规则（jvm.py:1157）匹配 `companion object ` 后进入 `class`
  状态；左花括号 `{` 现在匹配新增规则 → `Punctuation` 并 `#pop` 回 `root`，结束等待类名状态。
  `fun` 不再被误标为 `Name.Class`（AC9 不回退）。
- 命名 companion `companion object Foo {`：`Foo` 仍由 `kt_id` → `Name.Class`，行为不变（R7/AC8）。
- 普通/嵌套 `class` 名称（`Outer`、`Inner`）：仍为 `Name.Class`（R7/AC8）。
- `object : Type {` 对象表达式（jvm.py:1155）行为不变：`Runnable` 仍 `Name.Class`（R2/AC2）。
- 合法嵌套/结束标点（`{`/`}`）不退化：均按 `Punctuation` 标记，无 `Error`，源文本 token 重组无损（R7）。
- 改动不触及任何其他 lexer、非 Kotlin 规则或依赖。

## 3. 测试改动核对（R3 / R6 / R7 / AC3 / AC7 / AC8 / AC9 / C6）

`tests/test_regexlexer.py`：

- 既有 5 个 MyLexer 测试（`test_tuple`/`test_multiline`/`test_default`/`test_pop_empty_regular`/
  `test_pop_empty_tuple`）未被删除、跳过或削弱。
- 新增 Kotlin 回归（6 个）：
  - `test_kotlin_anonymous_companion_object`（AC1/AC9：`{` 为 Punctuation、无 `(Name.Class,'fun')`）
  - `test_kotlin_named_companion_object`（AC2/AC8：`Factory` 仍 Name.Class）
  - `test_kotlin_named_companion_nested_class`（AC8，本轮新增：`Outer`/`Foo`/`Inner` 均 Name.Class，
    `class` 为 Keyword.Declaration、所有 `{`/`}` 为 Punctuation、无 Error、token 重组等于输入）
  - `test_kotlin_anonymous_companion_does_not_consume_following_class`（AC2/AC7）
  - `test_kotlin_anonymous_companion_multiline_then_class`（AC7 多行形式）
  - `test_kotlin_object_expression_unchanged`（AC2）

## 4. fixture 与 CHANGES 核对（R4 / AC4）

- `tests/snippets/kotlin/test_anonymous_companion_object.txt`：新增，覆盖匿名 companion、命名
  companion、单行与多行后续 class，以及本轮新增的命名 companion 嵌套段落
  （`class OuterNested { companion object Foo { class Inner { } fun make() {} } }`）。
  隔离环境 golden 校验 1 passed，无 `Error`，token 重组等于输入。
- `CHANGES`：在 2.21.0 未发布段 `Updated lexers` 新增 Kotlin 条目（匿名 companion 左花括号按
  Punctuation 高亮并退出类名状态）；版本号未改、未虚构 issue/PR 编号、未改动无关条目。

## 5. 依赖与不相关行为（C2）

- `requirements.txt`、`pyproject.toml`、`tox.ini`、`pygments/__init__.py`、其他 lexer、其他测试：
  **零改动**（manifest 对比无相关差异）。
- 隔离测试依赖仅安装到 `/tmp/ci_test_deps_rev3`（工作区外），不修改项目依赖文件。

## 6. 结论

范围、业务规则、回归测试、fixture、CHANGES 与依赖均符合 plan revision 3 约束，**rule_review 通过**。
