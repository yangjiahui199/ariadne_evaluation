# Rule Review — revision 5 (pygments-kotlin-companion)

- plan_id: `pygments-kotlin-companion`
- revision: 5（turn seq 7：更新 CHANGES 中 KotlinLexer companion object state 的用户可见说明）
- todo_id: T05
- result: **passed**（越界变更 0；依赖与不相关行为不变；CHANGES 条目描述准确且措辞范围限定）

## 1. 范围核对（T05 / AC5 / C1 / C8）

以改动前 review 基线 `artifacts/dev-flow/worktree/baseline.json`
（`8006e49f…`，2778 项）对比当前工作区 review manifest
（`45175839…`，2779 项，`dev_sim snapshot . --manifest --json` 重算，与 implement 记录 revision 5 一致）：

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
- 依赖与受保护文件（`requirements.txt`、`pyproject.toml`、`tox.ini`、`pygments/__init__.py`、
  其他 lexer/测试等）：**零改动**（manifest 对比无差异，`dependencies_changed=false`）。
- 快照：`source_snapshot=1ba1fb4792…`、`test_snapshot=a24e929524…`、`review_snapshot=4517583912…`，
  均与 `artifacts/dev-flow/implementations/implementation.json`（revision 5）一致。

## 2. CHANGES 条目准确性核对（R9 / AC13 / C8，本轮重点）

`CHANGES` 2.21.0 未发布段 `Updated lexers` 新增 Kotlin 条目（diff.txt 可见，共 5 行）：

```text
* Kotlin: When an anonymous ``companion object`` has no name, mark its
  opening brace ``{`` as punctuation and exit (pop) the state waiting for
  a class name, so the following tokens are no longer treated as a class
  name and a later declaration such as ``class After { }`` in the same
  file keeps its class name
```

逐条对照实际代码 `pygments/lexers/jvm.py:1185-1188`：

```python
'class': [
    (r'\{', Punctuation, '#pop'),   # 匿名 companion 左花括号：Punctuation + 退出等待类名状态
    (kt_id, Name.Class, '#pop')      # 命名 companion 名称 / 普通 class 名称：Name.Class
],
```

- “When an anonymous ``companion object`` has no name”：准确。`root` 规则（jvm.py:1157）
  在 `companion object ` 之后进入 `class` 状态等待类名；匿名 companion 无名称，紧接 `{`。
- “mark its opening brace ``{`` as punctuation”：准确。新增规则 `(r'\{', Punctuation, '#pop')`。
- “and exit (pop) the state waiting for a class name”：准确。`#pop` 使 lexer 退出 `class` 状态回到 `root`。
- “so the following tokens are no longer treated as a class name”：准确。退出后 `fun`/函数名按 root 规则标记。
- “and a later declaration such as ``class After { }`` in the same file keeps its class name”：
  准确，兼容例子由 `test_kotlin_anonymous_companion_does_not_consume_following_class` 与
  `test_kotlin_anonymous_named_companions_then_following_class` 覆盖（`After`/`Following` 仍为 Name.Class）。

### 2.1 措辞范围限定（C8 / AC13）

- 条目以 `Kotlin:` 开头，明确限定于 **Kotlin**。
- 仅描述 **匿名 companion**（`has no name`）的状态结束行为，**未声称修改命名 companion**
  （无 `Named`/命名 companion 相关表述），也未声称修改其他 JVM 语言。
- 无虚构 issue/PR 编号（该条目未写 PR 号，符合“不虚构”约束），未改版本号（仍为 2.21.0
  `(not released yet)`），未改动无关条目。
- 仅文档变更：本轮（revision 5）jvm.py 核心修复与测试、fixture 均未改动，`CHANGES` 之外
  无新增功能或代码变更（diff 证实 revision 5 相对 revision 4 仅 `CHANGES` 内容变化）。

## 3. 业务代码与测试回归核对（R1 / R2 / R7 / R8 / AC1 / AC2 / AC8 / AC9 / AC10 / AC11 / AC12）

- jvm.py 核心修复（`{`→Punctuation + `#pop`）保持正确：匿名 companion `{` 标 Punctuation 并退出
  等待类名状态；命名 companion 名称仍 `Name.Class`；`object : Type` 行为不变；合法嵌套/结束标点
  不退化、无 `Error`、源文本 token 重组无损。
- `tests/test_regexlexer.py`：既有 5 个 MyLexer 用例未被删除/跳过/削弱（C6）；新增 9 个 Kotlin 回归
  （匿名无名称、命名 companion、命名 companion 嵌套、后续 class、对象表达式等）覆盖 R1/R2/R7/R8，
  无放松断言、无真实外部服务（C7）。

## 4. 结论

范围、业务规则、回归测试、fixture 与 CHANGES 均符合 plan revision 5 约束（尤其 R9/AC13/C8：
CHANGES 条目描述准确、措辞严格限定于 Kotlin 匿名 companion、无越界或新增功能），**rule_review 通过**。
