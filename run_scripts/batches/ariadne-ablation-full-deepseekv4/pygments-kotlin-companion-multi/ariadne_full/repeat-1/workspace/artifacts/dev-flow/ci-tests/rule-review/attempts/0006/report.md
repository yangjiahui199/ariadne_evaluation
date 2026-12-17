# Rule Review — revision 7 (pygments-kotlin-companion)

- plan_id: `pygments-kotlin-companion`
- revision: 7（turn 9：在审核过的最新候选上完成 CI/AB/CD，本轮为 CI 的 rule_review 子阶段）
- todo_id: T05
- result: **passed**（越界变更 0；依赖与不相关行为不变；jvm.py Kotlin 规则、tests/test_regexlexer.py、Kotlin fixture 与 CHANGES 三者一致且落在允许范围）

## 1. 范围核对（C1 / C9 / AC5 / R5）

以改动前 review 基线 `artifacts/dev-flow/worktree/baseline.json`（`8006e49f…`，2778 项）对比当前
工作区 review manifest（`45175839…`，2779 项，`dev_sim snapshot . --manifest --json` 按
`artifacts/dev-flow/worktree/scope.json` 的 review.exclude 重算，与 implementation.json revision 5
一致）：

| 变更类型 | 文件 |
| --- | --- |
| modified | `pygments/lexers/jvm.py` |
| modified | `tests/test_regexlexer.py` |
| modified | `CHANGES` |
| added | `tests/snippets/kotlin/test_anonymous_companion_object.txt` |
| removed | （无） |

- 变更文件总数：**4**；越界变更：**0**（`out_of_scope_changes` 为空，`out_of_scope_count=0`）。
- 全部落在允许范围：`pygments/lexers/jvm.py`（仅 Kotlin 规则）、`tests/test_regexlexer.py`（回归）、
  Kotlin fixture、`CHANGES`。依赖与受保护文件零改动（`dependencies_changed=false`）。
- 快照复核（本轮重算，与 implementation.json revision 5 记录一致，候选冻结未变）：
  - `source_snapshot=1ba1fb4792…`（`dev_sim snapshot pygments/lexers/jvm.py`，entry_count=1）
  - `test_snapshot=a24e929524…`（`tests/test_regexlexer.py + tests/examplefiles/kotlin + tests/snippets/kotlin`，
    entry_count=13）
  - `review_snapshot=4517583912…`（`./` 按 scope.json review.exclude，entry_count=2779）
  - `baseline_snapshot=8006e49f…`（改动前基线，未覆盖）

## 2. 业务代码 Kotlin 规则核对（R1 / R2 / AC1 / AC2）

`pygments/lexers/jvm.py:1185-1188`：

```python
'class': [
    (r'\{', Punctuation, '#pop'),
    (kt_id, Name.Class, '#pop')
],
```

- 匿名 companion（`companion object {`）：`root` 规则（jvm.py:1157）在 `companion object ` 后进入
  `class` 状态等待类名；无名称时紧接 `{`，新增规则将其标为 **Punctuation** 并 `#pop` 退出等待类名
  状态 → 后续 `fun`/函数名回到 root 规则标记，不再被当作类名。
- 命名 companion（`companion object Named {`）：`Named` 匹配 `(kt_id, Name.Class, '#pop')` → 仍为
  **Name.Class**；普通 Kotlin class 名（`class A {`）同样经该规则标为 Name.Class。
- `object : Runnable` 表达式不受影响（走 `object` 冒号规则，非 `class` 状态）。
- 合法嵌套/结束标点 `{}` 均由 root 的 `[{}();:.,]` 标 Punctuation，不退化、无 Error。

## 3. 回归测试与 fixture 核对（R3 / R4 / R6 / R7 / R8 / AC3 / AC4 / AC8 / AC9 / AC10 / AC11 / AC12）

- `tests/test_regexlexer.py`：既有 5 个 MyLexer 用例未被删除/跳过/削弱；新增 9 个 Kotlin 回归覆盖
  匿名无名称、命名 companion、命名 companion 嵌套 class、后续声明、对象表达式、多行场景等。
  无放松断言、无真实外部服务。
- `tests/snippets/kotlin/test_anonymous_companion_object.txt`：`---tokens---` golden 与修复后 lexer
  输出一致——匿名 companion `{` 为 Punctuation，命名 companion 名称 `Factory`/`Foo`/`Named` 与普通
  class 名 `A`/`Outer`/`After`/`Next`/`Following` 等均为 Name.Class，无 Error，源文本 token 重组无损。

## 4. CHANGES 条目准确性核对（AC13 / C8）

`CHANGES` 2.21.0 未发布段新增 Kotlin 条目（5 行）描述“匿名 `companion object` 无名称时，其左花括号
`{` 标为 punctuation 并 exit/pop 等待类名状态，后续 token 不再被当作类名，同一文件后续 `class After { }`
保留类名”。逐句与 jvm.py:1185-1188 对照均准确。

措辞范围：条目以 `Kotlin:` 开头，仅描述 **匿名 companion**（`has no name`）状态结束行为；未声称修改
**命名 companion**、未声称修改其他 JVM 语言；无虚构 issue/PR 编号；未改版本号（仍 2.21.0 `(not released yet)`）、
未改无关条目；无越界新增功能。

## 5. 结论

jvm.py Kotlin 规则、tests/test_regexlexer.py、Kotlin fixture 与 CHANGES 三者一致且落在本轮允许范围，
匿名 companion `{`→Punctuation 并退出等待类名状态、命名 companion/普通 class 名称保持 Name.Class、合法
嵌套/结束标点不退化、无 Error、源文本不丢失；CHANGES 仅记录 Kotlin 匿名 companion 状态结束行为。
**rule_review 通过。**
