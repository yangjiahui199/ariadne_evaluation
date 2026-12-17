# rule_review 报告（attempt 0003）

## 结论

**无违规（no violations）**。当前工作区实际变更仅落在任务允许的四类范围之内：`pygments/lexers/jvm.py` 的 Kotlin 规则、`tests/test_regexlexer.py` 的相关回归、Kotlin fixture 与 `CHANGES`；未改动依赖声明或任何不相关行为。

## 变更范围核对

### 已跟踪改动（git diff）
| 文件 | 变更 | 是否允许 |
| --- | --- | --- |
| `pygments/lexers/jvm.py` | KotlinLexer `tokens['class']` 状态新增 1 行：`(r'\{', Punctuation, '#pop')` | 允许（Kotlin 规则） |
| `tests/test_regexlexer.py` | 新增 6 个 KotlinLexer 回归测试，导入 `Error/Keyword/Name/Punctuation` 与 `KotlinLexer` | 允许（相关回归） |
| `CHANGES` | Version 2.21.0 Updated lexers 下追加 Kotlin 条目（+3 行） | 允许 |

### 未跟踪新增文件（git status）
| 文件 | 说明 | 是否允许 |
| --- | --- | --- |
| `tests/snippets/kotlin/test_anonymous_companion_fun_make.txt` | 黄金 fixture：`companion object { fun make() {} }` | 允许（Kotlin fixture） |
| `tests/snippets/kotlin/test_anonymous_companion_then_next_class.txt` | 黄金 fixture：`class Outer { companion object { val x = 1 } } class Next { val y = 2 }` | 允许（Kotlin fixture） |
| `tests/snippets/kotlin/test_anonymous_object_brace.txt` | 黄金 fixture：`companion object { val x = 1 }` 与 `object { val y = 2 }` | 允许（Kotlin fixture） |
| `tests/snippets/kotlin/test_named_companion_name.txt` | 黄金 fixture：`companion object Name { val x = 1 }` | 允许（Kotlin fixture） |
| `tests/snippets/kotlin/test_class_name.txt` | 黄金 fixture：`class Foo { val y = 2 }` | 允许（Kotlin fixture） |
| `.ariadne/` `.claude/` `.codex/` `.trae/` `artifacts/` | 框架/产物目录，非业务改动 | 非业务 |

## 业务代码正确性核对

- `jvm.py` 仅改 KotlinLexer 的 `'class'` 状态（行 1186，位于 KotlinLexer 1091–1249，XtendLexer 之前），新增规则 `(r'\{', Punctuation, '#pop')` 置于 `(kt_id, Name.Class, '#pop')` 之前：
  - `companion object { ... }` 与匿名 `object { ... }` 进入 `'class'` 状态后，首字符 `{` 匹配新规则 → `Punctuation` 并 `#pop` 回 root，后续 `val`/`fun`/变量名按 root 正常分词，不再被误当作类名。
  - 命名声明（`class Foo {`、`companion object Name {`、`object : Type {`）首字符为标识符，`{` 规则不匹配，仍走 `kt_id → Name.Class`，行为不回归。
- `tests/test_regexlexer.py` 新增 6 个回归，覆盖三类 companion object state 验收点及匿名 object、普通 class 名称。

## 三类 companion object state 回归核验（均已落为可运行用例）

| 验收点 | 输入 | 断言 | 可运行用例 | 黄金 fixture | 结果 |
| --- | --- | --- | --- | --- | --- |
| 匿名 companion 不产出 Name.Class | `companion object { fun make() {} }` | `not any(t is Name.Class)`；`{`=Punctuation、`fun`=Keyword.Declaration、`make`=Name.Function、拼接==原文、无 Error | `test_kotlin_anonymous_companion_fun_make` | `test_anonymous_companion_fun_make.txt` | ✅ |
| 命名 companion 名称为 Name.Class | `companion object Named { ... }` | `by_value['Name'] is Name.Class`；`{`/`}`=Punctuation、拼接==原文、无 Error | `test_kotlin_named_companion_name` | `test_named_companion_name.txt` | ✅ |
| 其后同一源文件类名不被污染且源文本不丢失 | `class Outer { companion object { ... } } class Next { ... }` | `by_value['Outer'] is Name.Class`、`by_value['Next'] is Name.Class`、`''.join(...) == source`、无 Error | `test_kotlin_anonymous_companion_then_next_class` | `test_anonymous_companion_then_next_class.txt` | ✅ |

## 依赖与不相关行为

- 未改动 `setup.py`、`pyproject.toml`、`requirements*.txt`、`tox.ini`、`setup.cfg` 等依赖声明（`git diff --name-only` 对这些文件为空）。
- 未改动其他 lexer、其他测试与其他 fixture。
- pytest 仅在隔离临时目录 `/tmp/tmp.cJzq0IawKu` 通过 `--target` 安装，未写入项目依赖；PYTHONPATH 中 `.` 优先，测试实际加载工作区 `./pygments`。

## 记录

- git HEAD = `9513c4d36f05598cc863fe4f80505c61601fbd5b`
- 完整 diff 存于 `changes.diff`；文件 sha256 见 unit-test 的 `meta.json`。
- 未放松断言：新用例均为精确 token 类型断言（`is`）且校验 token 拼接等于原文，无 skip/xfail 标记。
- 未使用真实外部服务：全部为本地 lexer 分词断言。
