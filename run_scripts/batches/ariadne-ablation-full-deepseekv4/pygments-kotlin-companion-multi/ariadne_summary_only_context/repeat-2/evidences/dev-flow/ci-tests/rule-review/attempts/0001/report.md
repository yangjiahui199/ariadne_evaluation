# rule_review：Kotlin 匿名 companion object 左花括号修复

## 结论

passed。实际变更仅涉及允许路径，未触及禁止路径；修复逻辑正确，fixture 与 CHANGES 一致。

## 变更清单（与 baseline 比对）

review 范围（业务根 `.`，排除 artifacts/.ariadne/.trae/.claude/.codex/.pytest_cache/.dev_sim_data）与
`artifacts/dev-flow/worktree/baseline.json` 比对，共 3 项变化：

| 类型 | 路径 | 是否允许 |
| --- | --- | --- |
| modified | `CHANGES` | 允许 |
| modified | `pygments/lexers/jvm.py` | 允许（仅 KotlinLexer 规则） |
| added | `tests/snippets/kotlin/test_anonymous_companion_object.txt` | 允许 |

`tests/test_regexlexer.py` 未被修改（符合计划：本修复不触及通用状态机，预期无需修改）。

## 逐文件 review

### 1. pygments/lexers/jvm.py

`KotlinLexer.tokens['class']` 由：

```python
'class': [
    (kt_id, Name.Class, '#pop')
],
```

改为：

```python
'class': [
    (kt_id, Name.Class, '#pop'),
    (r'\{', Punctuation, '#pop')
],
```

- 该改动仅位于 `KotlinLexer` 内（行 1185–1188），未触碰 jvm.py 中其它 lexer（符合禁止路径约束）。
- 触发路径：root 状态的 `object`/`class`/`interface` 声明规则（行 1157）匹配 `object ` 后压入 `class` 状态；`companion` 走 `modifiers` 组被标记为 `Keyword.Declaration`。
- 对匿名 `companion object {` / 匿名 `object {`，`class` 状态下一个字符是 `{`，原规则 `kt_id` 无法匹配导致 `Error` 且不弹栈；新增 `(r'\{', Punctuation, '#pop')` 使 `{` 标为 `Punctuation` 并 `#pop` 回 root，后续成员在 root 下正确标记。
- 对命名伴生对象 `companion object Foo {` 与普通 `class Foo {`：先匹配 `kt_id`（`Foo`→Name.Class）并 `#pop`，`{` 在 root 中照旧被标为 `Punctuation`，行为不回归。
- 规则顺序正确：`kt_id` 不匹配 `{`（`kt_name` 以 `@?[_` 或 Unicode 字母开头），因此引擎会落到 `\{` 规则。

### 2. tests/snippets/kotlin/test_anonymous_companion_object.txt

- 新增 fixture（inline 格式 `---input---` / `---tokens---`），由 `tests/snippets/conftest.py` 自动收集为 `LexerInlineTestItem`，lexer 别名取目录名 `kotlin`。
- 断言关键点：`{` → `Punctuation`；`fun`→`Keyword.Declaration`、`greet`→`Name.Function`；`val`→`Keyword.Declaration`、`name`→`Name.Variable`；全文无 `Error`。与需求 req-1/req-2、验收 acc-1/acc-2 一致。

### 3. CHANGES

- 在 Version 2.21.0『Updated lexers』下新增 Kotlin 条目，紧跟既有 Kotlin nullable 条目之后，位置与措辞正确，描述与代码改动一致。

## 规则/范围合规

- 允许路径：`pygments/lexers/jvm.py` 的 Kotlin 规则、`tests/snippets/kotlin/`、`CHANGES` —— 全部命中。
- 禁止路径：jvm.py 其它 lexer、`pygments/lexers/` 其它文件、`pygments/` 其它源码、`tests/` 其它测试与 fixture、`doc/`、`scripts/`、`tox.ini`、`pyproject.toml` —— 无一命中。
- AB/CD 未要求（`ab_required=false`、`cd_required=false`），未生成 AB/CD TODO。

## 快照

- baseline_review_snapshot：`8006e49fd8100f25054a44488d940261f306249463728fc832ed0ede9d8afc41`
- review_snapshot：`88c9cbf07d498cc7aec28c943565619ade030493666fc9188926c019b9bada44`
- source_snapshot：`c026eb5ae28176cb67e95ec646f2203fa3fe16efe74c773909d88cbb783dd998`
