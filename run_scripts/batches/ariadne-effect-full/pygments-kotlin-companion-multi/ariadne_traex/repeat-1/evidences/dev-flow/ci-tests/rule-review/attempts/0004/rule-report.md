# Rule Review — attempt 0004

## 结论

**no_violation**：当前工作区 `git diff`（HEAD → 工作区）仅涉及允许文件，无依赖文件或不相关业务行为变更。

## 变更文件核对

`git diff --name-only` 实际返回：

| 文件 | 是否允许 | 说明 |
| --- | --- | --- |
| `pygments/lexers/jvm.py` | 允许 | 仅 `KotlinLexer` 的 `class` 状态新增 `(r'\{', Punctuation, '#pop')` 规则（3 行 + 1 注释），未触碰其它词法器或 Kotlin 之外的部分 |
| `tests/test_regexlexer.py` | 允许 | 新增三个 Kotlin 回归测试（`test_kotlin_anonymous_companion`、`test_kotlin_next_class_after_anonymous_companion`、`test_kotlin_named_companion_and_class_names`）及所需 import |
| `tests/examplefiles/kotlin/example.kt` | 允许 | 追加 `Person`（匿名 companion）、`Address`、`Greeter`（命名 companion `Foo`）用例 |
| `tests/examplefiles/kotlin/example.kt.output` | 允许 | golden 输出相应重生成 |
| `CHANGES` | 允许 | 2.21.0 Kotlin 小节新增修复条目 |

## 禁止项核对

- 依赖/构建配置（`requirements.txt`、`pyproject.toml`、`setup.py`、`tox.ini`、`Makefile`、`*.cfg`、`*.toml` 等）：**无变更**。
- `jvm.py` 的 Kotlin 规则之外：**无变更**（diff 上下文确认变更位于 `class KotlinLexer(RegexLexer):` 的 `'class'` 状态内，新增规则位于 `(kt_id, Name.Class, '#pop')` 之前）。
- 其它词法器/测试文件/fixture：**无变更**。
- 不相关业务行为：**无**。修复仅使匿名 `object`/`companion object` 的左花括号 `{` 标记为 Punctuation 并退出等待类名的 `class` 状态；命名 companion（`companion object Foo`）仍由 `kt_id` 命中为 `Name.Class`，普通 `class` 名称也保持 `Name.Class`，行为不退化。

## 快照

- baseline_snapshot：`8006e49fd8100f25054a44488d940261f306249463728fc832ed0ede9d8afc41`（固定基线，不覆盖）
- review_snapshot：`745cef7e504244a6b2859f9efb8470c93914e7aeb78cb4e3e2554c27bbbc52af`
- source_snapshot：`f514f2e721f7db546486f6f84a0f61970656957c75b3d1fe63fbd8fc6086fa4b`

说明：快照计算前清除了运行期生成的 `__pycache__`，source/test/review 三组 snapshot_id 分别与上一轮通过记录一致，证明当前业务/测试内容与已核验状态字节一致。
