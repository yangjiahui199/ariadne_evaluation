# rule_review 报告（attempt 0001）

## 结论

**无违规（no violations）**。实际变更仅落在任务允许的四类范围之内，未改动依赖声明与任何不相关行为。

## 变更范围核对

### 已跟踪改动（git diff）
| 文件 | 变更 | 是否允许 |
| --- | --- | --- |
| `pygments/lexers/jvm.py` | KotlinLexer `tokens['class']` 状态新增 1 行：`(r'\{', Punctuation, '#pop')` | 允许（Kotlin 规则） |
| `tests/test_regexlexer.py` | 新增 3 个 KotlinLexer 回归测试，导入 `Error/Keyword/Name/Punctuation/Text/Whitespace` 与 `KotlinLexer`（净 +51/-1） | 允许（相关回归） |
| `CHANGES` | Version 2.21.0 Updated lexers 下追加 Kotlin 条目（+3 行） | 允许 |

### 未跟踪新增文件（git status）
| 文件 | 说明 | 是否允许 |
| --- | --- | --- |
| `tests/snippets/kotlin/test_anonymous_object_brace.txt` | 黄金 fixture：`companion object { ... }` 与 `object { ... }` | 允许（Kotlin fixture） |
| `tests/snippets/kotlin/test_anonymous_companion_then_next_class.txt` | 黄金 fixture：`class Outer { companion object { val x = 1 } } class Next { val y = 2 }` | 允许（Kotlin fixture） |
| `.ariadne/` `.claude/` `.codex/` `.trae/` `artifacts/` | 框架/产物目录，非业务改动，review 范围已排除 | 非业务 |

## 业务代码正确性核对

- `jvm.py` 仅改 KotlinLexer 的 `'class'` 状态，新增规则 `(r'\{', Punctuation, '#pop')` 置于 `(kt_id, Name.Class, '#pop')` 之前：
  - `companion object { ... }` 与匿名 `object { ... }` 进入 `'class'` 状态后，首个字符 `{` 匹配新规则 → `Punctuation` 并 `#pop` 回 root，后续 `val`/变量名按 root 正常分词，不再被误当作类名。
  - 命名声明（`class Foo {`、`object Foo {`、`object : Type {`）首字符为标识符，`{` 规则不匹配，仍走 `kt_id → Name.Class`，行为不回归。
- `tests/test_regexlexer.py` 新增：
  - `test_kotlin_anonymous_companion_object_brace`（`{` 为 Punctuation、`val` 为 Keyword.Declaration、`x` 为 Name.Variable、无 Error）
  - `test_kotlin_anonymous_object_brace`（匿名 `object { ... }` 同机制）
  - `test_kotlin_anonymous_companion_then_next_class`（`class Outer { companion object { val x = 1 } } class Next { val y = 2 }` 中 `Outer`/`Next` 为 Name.Class、`{`/`}` 为 Punctuation、`val` 为 Keyword.Declaration、`x`/`y` 为 Name.Variable、无 Error，且 `''.join(token 值) == source` 校验全文无丢失）。
- 黄金 fixture 覆盖上述输入与 token 流，`Next` 为 Name.Class、无 Error、token 值拼接完整。

## 依赖与不相关行为

- 未改动 `setup.py`、`pyproject.toml`、`requirements*.txt`、`tox.ini` 等依赖声明。
- 未改动其他 lexer、其他测试与其他 fixture。
- pytest 仅在隔离目录 `/tmp/tmp.JpMxpFTS2p` 临时安装（`--target`），未写入项目依赖。

## 快照

- `baseline_snapshot` = `8006e49fd8100f25054a44488d940261f306249463728fc832ed0ede9d8afc41`（改动前基线）
- `review_snapshot` = `710c5497960816b4a5c1f32c42e0e38afd29fd1aca023b84dc3e441cd8c2b134`
- `source_snapshot` = `d50dd1f00e9e118055fbfe82f532d7689c864bcd97561372ae72d3ee0e02e749`
- 三组快照均已用 `dev_sim snapshot` 复核，与 `artifacts/dev-flow/implementations/source.json` 记录一致。
