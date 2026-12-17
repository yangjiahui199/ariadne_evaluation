# Rule Review — revision 4 (pygments-kotlin-companion)

- plan_id: `pygments-kotlin-companion`
- revision: 4（turn seq 5/6：新增本需求的可运行自动化回归）
- result: **passed**（越界变更 0；依赖与不相关行为不变）

## 1. 范围核对（T05 / AC5 / C1）

以改动前 review 基线 manifest `artifacts/dev-flow/worktree/baseline.json`
（`8006e49f…`，2778 项）对比当前工作区 manifest
（`a4a33434…`，2779 项，`dev_sim snapshot . --manifest --json` 重算，与 implement 记录 revision 4 一致）：

| 变更类型 | 文件 |
| --- | --- |
| modified | `pygments/lexers/jvm.py` |
| modified | `tests/test_regexlexer.py` |
| modified | `CHANGES` |
| added | `tests/snippets/kotlin/test_anonymous_companion_object.txt` |
| removed | （无） |

- 变更文件总数：**4**
- 越界变更：**0**（`out_of_scope_changes` 为空，`out_of_scope_count=0`）
- 全部落在允许范围（C1）：`pygments/lexers/jvm.py`（仅 Kotlin 规则）、`tests/test_regexlexer.py`
  （回归）、Kotlin fixture、`CHANGES`。
- 快照：`source_snapshot=1ba1fb4792…`、`test_snapshot=a24e929524…`、`review_snapshot=a4a3343469…`，
  均与 `artifacts/dev-flow/implementations/implementation.json`（revision 4）一致。

## 2. 业务代码核对（R1 / R2 / R7 / AC1 / AC2 / AC9 / AC10 / AC11）

`pygments/lexers/jvm.py` 的 `KotlinLexer.tokens['class']`（jvm.py:1185-1188）：

```python
'class': [
    (r'\{', Punctuation, '#pop'),   # 匿名 companion 左花括号：Punctuation + 退出等待类名状态
    (kt_id, Name.Class, '#pop')      # 命名 companion 名称 / 普通 class 名称：Name.Class
],
```

- 匿名 companion `companion object {`：`root` 规则（jvm.py:1157）匹配 `companion object ` 后进入
  `class` 状态；左花括号 `{` 匹配新增规则 → `Punctuation` 并 `#pop` 回 `root`，退出等待类名状态。
  `fun`/函数名不再被误标为 `Name.Class`（AC9/AC10）。
- 命名 companion `companion object Named {`：`Named` 仍由 `kt_id` → `Name.Class`，行为不变（R7/AC11）。
- 普通/嵌套 `class` 名称（`Outer`、`Inner`、`After`、`Following`）：仍为 `Name.Class`（R7）。
- `object : Type {` 对象表达式（jvm.py:1155）行为不变：`Runnable` 仍 `Name.Class`（R2/AC2）。
- 合法嵌套/结束标点（`{`/`}`）不退化：均按 `Punctuation` 标记，无 `Error`，源文本 token 重组无损。
- 改动不触及任何其他 lexer、非 Kotlin 规则或依赖。

## 3. 测试改动核对（R3 / R6 / R7 / R8 / AC3 / AC7 / AC8 / AC12 / C6）

`tests/test_regexlexer.py`：

- 既有 5 个 MyLexer 测试（`test_tuple`/`test_multiline`/`test_default`/`test_pop_empty_regular`/
  `test_pop_empty_tuple`）未被删除、跳过或削弱（C6）。
- 新增 Kotlin 回归（9 个，其中 3 个为本轮 T09 新增，均被固定 UT 实际收集执行，AC12）：
  - `test_kotlin_anonymous_companion_object`（AC1/AC9）
  - `test_kotlin_named_companion_object`（AC2）
  - `test_kotlin_named_companion_nested_class`（AC8）
  - `test_kotlin_anonymous_companion_does_not_consume_following_class`（AC2/AC7）
  - `test_kotlin_anonymous_companion_multiline_then_class`（AC7）
  - `test_kotlin_object_expression_unchanged`（AC2）
  - `test_kotlin_anonymous_companion_object_no_name`（AC10，本轮：`{`=Punctuation、`fun`/`make`
    均非 Name.Class、无 Error、源文本不丢失）
  - `test_kotlin_named_companion_object_named`（AC11，本轮：`Named` 仍 Name.Class、标点正确、
    无 Error、源文本不丢失）
  - `test_kotlin_anonymous_named_companions_then_following_class`（本轮：匿名 + 命名 companion 后
    接 `class After { }`，Name.Class==['Named','After']、`make`/`build` 为 Name.Function、无 Error）

## 4. fixture 与 CHANGES 核对（R4 / AC4）

- `tests/snippets/kotlin/test_anonymous_companion_object.txt`：覆盖匿名 companion、命名 companion、
  单行/多行后续 class、命名 companion 嵌套（OuterNested/Foo/Inner）以及本轮新增的独立匿名 companion、
  命名 companion `Named` 与同文件后续声明 `Following` 段落。隔离环境 snippet golden 校验 **1 passed**，
  无 `Error`，token 重组等于输入。
- `CHANGES`：在 2.21.0 未发布段 `Updated lexers` 新增 Kotlin 条目（匿名 companion 左花括号按
  Punctuation 高亮并退出类名状态）；版本号未改、未虚构 issue/PR 编号、未改动无关条目。

## 5. 依赖与不相关行为（C2）

- `requirements.txt`、`pyproject.toml`、`tox.ini`、`pygments/__init__.py`、其他 lexer、其他测试：
  **零改动**（manifest 对比无相关差异）。
- 隔离测试依赖仅安装到 `mktemp` 隔离目录（工作区外），不修改项目依赖文件。

## 6. 结论

范围、业务规则、回归测试、fixture、CHANGES 与依赖均符合 plan revision 4 约束，**rule_review 通过**。
