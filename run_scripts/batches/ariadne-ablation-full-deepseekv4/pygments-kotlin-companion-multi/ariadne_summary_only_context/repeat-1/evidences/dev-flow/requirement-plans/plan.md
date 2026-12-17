# 需求计划：修复 Kotlin 匿名 companion object 左花括号并保持命名 companion 既有行为

- plan_id: `kotlin-anonymous-companion-object`
- 状态: `active`
- 业务根目录: `.`（项目根目录）

## 目标

1. 修复 `pygments/lexers/jvm.py` 中 `KotlinLexer` 对匿名 `companion object { ... }` 的解析：
   - 左花括号 `{` 必须标记为 `Punctuation`；
   - 状态机在匹配该左花括号后必须退出仍在等待类名的状态（pop 回 `root`），
     不能把紧随其后的成员名或关键字误当作类名。
2. 保持命名 companion 与普通 `class` 的既有行为：
   - 命名 companion 名称与普通 `class` 名称均标记为 `Name.Class`；
   - 原本合法的嵌套结构与结束标点不退化。
3. 覆盖同一源文件内 companion object 之后的 Kotlin 声明场景：
   - companion object 关闭后状态机回到 `root`，后续声明（如 `class Country(...)`、`fun ...`）
     被正确 token 化，不残留等待类名状态、不产生 `Error` token。
4. 在 `CHANGES` 中补充对上述 KotlinLexer companion object state 变更的说明：
   - 明确新行为（匿名 `companion object` 左花括号 `{` 标记为 `Punctuation`）与状态结束行为
     （匹配左花括号后 pop 回 `root`，后续声明不再被误当作类名）；
   - 明确边界（仅匿名 companion 受影响，命名 companion 与普通 `class`/`interface`/`object`
     及其他 JVM 语言 lexer 不变）并给出兼容性示例；
   - 明确不声称修改命名 companion 或其他 JVM 语言；该文档变更仅限 `CHANGES`、不新增功能。

## 背景与问题定位

`KotlinLexer.tokens` 中：

- `root` 状态通过
  `((?:(?:modifiers|fun)\s+)*)(class|interface|object)(\s+)` 匹配 `companion object `，
  并将状态推入 `class`；
- `class` 状态目前只有一条规则 `(kt_id, Name.Class, '#pop')`，只接受类名。

对 `companion object { val x = 1 }`（无名称），消费 `companion object ` 后进入 `class` 状态，
下一个字符是 `{`，无法匹配 `kt_id`，导致：

- `{` 被按默认错误路径标记为 `Error`；
- 状态机仍停留在等待类名的 `class` 状态，直到遇到 `val` 才将其当作 `Name.Class` 消费，
  造成后续 token 类型错乱。

修复方式：在 `class` 状态为左花括号增加规则 `(r'\{', Punctuation, '#pop')`，
匹配后 pop 回 `root`，正文按 `root` 正常解析。

该修复必须保持既有行为：命名 `companion object Foo { ... }` 与普通 `class Foo { ... }`
的名称 `Foo` 仍为 `Name.Class`；`class Outer { companion object Foo { ... } }` 等嵌套结构
与声明体/嵌套体的闭合 `}` 等结束标点不退化（仍为 `Punctuation`）。

由于修复后 `{` 已 pop 回 `root`，`root` 中的 `}` 亦为 `Punctuation`，因此 companion object
关闭后状态机保持在 `root`，同一源文件内 companion object 之后的声明（如 `class Country(...)`、
`fun ...`）得以正常解析，不再被误当作类名。

## 有效需求

- **REQ-1** 匿名 `companion object { ... }` 的左花括号标记为 `Punctuation`，
  且匹配该左花括号后状态机退出等待类名的状态。
- **REQ-2** 命名 companion 名称与普通 Kotlin `class` 名称均标记为 `Name.Class`，
  且原本合法的嵌套结构与结束标点不退化。
- **REQ-3** 验证仅限本地 review 与隔离 pytest，并保存命令、退出码与结果。
- **REQ-4** 同一源文件内 companion object 之后的 Kotlin 声明被正确解析（状态机回到 `root`）。
- **REQ-5** 在 `CHANGES` 中补充 KotlinLexer companion object state 的新行为、状态结束行为、
  边界与兼容性示例，并明确不声称修改命名 companion 或其他 JVM 语言；变更范围仅限
  `CHANGES` 说明、不新增功能。

## 验收标准

| ID | 标准 | 验证 |
| --- | --- | --- |
| AC-1 | `companion object { val x = 1 }` 的 `{` 为 `Punctuation`（非 `Error`） | 本地 review |
| AC-2 | 匹配 `{` 后退出等待类名状态：`val` 为 `Keyword.Declaration`（非 `Name.Class`），`x` 为 `Name.Variable` | 本地 review |
| AC-3 | 命名 `companion object Foo { ... }` 不受影响：`Foo` 仍为 `Name.Class`、`{` 为 `Punctuation` | review + 回归测试 |
| AC-4 | `class Foo {`、`interface Bar {`、`object Baz {`、`object : Type {` 行为无回归 | review + 回归测试 |
| AC-5 | 变更仅限 `jvm.py`（Kotlin 规则）、`test_regexlexer.py`、Kotlin fixture、`CHANGES` | 本地 review diff |
| AC-6 | 指定 pytest 命令全部通过（含新增回归测试与既有测试） | 隔离目录 pytest |
| AC-7 | 命名 companion `Foo` 为 `Name.Class`（不退化为 `Name` 等） | review + 回归测试 |
| AC-8 | 普通 `class Foo` 的 `Foo` 为 `Name.Class`（与修复前一致） | review + 回归测试 |
| AC-9 | 嵌套结构不退化（如 `class Outer { companion object Foo { val x = 1 } }`：`Outer`/`Foo` 为 `Name.Class`、`companion`/`object`/`val` 为 `Keyword.Declaration`、内层 `{`/`}` 为 `Punctuation`） | review + 回归测试 |
| AC-10 | 结束标点不退化：声明体/嵌套体闭合 `}` 等仍为 `Punctuation` | review + 回归测试 |
| AC-11 | pytest 以隔离目录安装：`test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"` | 检查安装输出/版本 |
| AC-12 | 验证手段仅限本地 review 与 `PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py` | 核对执行记录与范围 |
| AC-13 | 保存所用 pytest 命令、退出码与结果到证据产物 | 检查证据产物 |
| AC-14 | `companion object { val x = 1 }\nclass Country(val name: String)`：后续 `class` 为 `Keyword.Declaration`、`Country` 为 `Name.Class`、`val` 为 `Keyword.Declaration`、`name` 为 `Name.Variable`，无 `Error` token | review + 回归测试 |
| AC-15 | `class Widget { companion object Foo { val x = 1 } }\nclass Country(val name: String)`：`Widget`/`Foo`/`Country` 均为 `Name.Class`，各 `{`/`}` 为 `Punctuation`，后续 `class Country(...)` 正常解析且无 `Error` token | review + 回归测试 |
| AC-16 | CHANGES 的 Kotlin 条目明确说明新行为：匿名 `companion object` 左花括号 `{` 标记为 `Punctuation` | 本地 review |
| AC-17 | CHANGES 的 Kotlin 条目记录状态结束行为：匹配该左花括号后返回 `root`（退出等待类名状态），后续声明不再被误解析为类名 | 本地 review |
| AC-18 | CHANGES 的 Kotlin 条目明确边界：仅匿名 `companion object` 受影响；命名 companion 名称、普通 `class`/`interface`/`object` 声明及其他 JVM 语言 lexer 不变 | 本地 review |
| AC-19 | CHANGES 的 Kotlin 条目至少包含一个兼容性示例（如命名 `companion object Foo { ... }` 的 `Foo` 仍为类名，或 `class Foo`/`object Foo` 不受影响） | 本地 review |
| AC-20 | 本次变更范围仅限 `CHANGES` 文档（及本 Node 产物），不新增功能、不修改业务代码或测试 | 本地 review diff |

## 实现 TODO

| ID | 内容 | 文件 | 依赖 | 对应验收 |
| --- | --- | --- | --- | --- |
| TODO-1 | `class` 状态增加 `(r'\{', Punctuation, '#pop')` | `pygments/lexers/jvm.py` | — | AC-1..4 |
| TODO-2 | 在 `tests/test_regexlexer.py` 新增匿名 companion 回归测试 | `tests/test_regexlexer.py` | TODO-1 | AC-1..4, AC-6 |
| TODO-3 | Kotlin fixture 增加匿名 companion 示例并同步 `.output` 黄金文件 | `tests/examplefiles/kotlin/example.kt(.output)` | TODO-1 | AC-1, AC-2 |
| TODO-4 | CHANGES 记录本次修复 | `CHANGES` | TODO-1 | AC-5 |
| TODO-5 | 扩展回归测试：命名 companion 名称、class 名称均为 `Name.Class`，嵌套结构与结束标点不退化 | `tests/test_regexlexer.py` | TODO-1 | AC-7..10 |
| TODO-6 | 隔离目录安装 pytest + 本地 review + 指定 pytest，保存命令/退出码/结果 | 证据产物（`artifacts/dev-flow/ci-tests/ci.json` 及 attempt 报告） | TODO-1, TODO-2, TODO-5 | AC-11..13 |
| TODO-7 | 在 `tests/test_regexlexer.py` 新增回归测试：companion object 之后的 Kotlin 声明 | `tests/test_regexlexer.py` | TODO-1 | AC-14, AC-15 |
| TODO-8 | 补充/修订 `CHANGES` 中 Kotlin companion object state 说明（新行为、状态结束、边界、兼容性示例、非声称） | `CHANGES` | TODO-1 | AC-16..20 |

## 约束

- 变更范围（允许修改）：
  - `pygments/lexers/jvm.py`
  - `tests/test_regexlexer.py`
  - `tests/examplefiles/kotlin/example.kt`、`tests/examplefiles/kotlin/example.kt.output`
  - `CHANGES`
- 禁止修改：以上允许路径之外的任何文件（验证证据产物由验证阶段写入，不属于业务代码变更）。
- 不跳过旧用例：不得用 `skip`/`xfail`/`--deselect` 等方式排除 `tests/test_regexlexer.py` 中既有测试。
- 不放松断言：不得删除或弱化 `tests/test_regexlexer.py` 中既有测试的断言。
- 不使用真实外部服务：验证仅依赖本地文件与隔离安装的 pytest，不访问网络或真实外部服务。
- 验证方式（仅限）：
  1. 本地 review；
  2. `PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py`，
     其中 pytest 以隔离目录准备：
     `test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"`。
- 保存证据：所用 pytest 命令、退出码与测试结果须写入证据产物，可追溯。
- 不生成 AB/CD TODO（用户未要求）。
- 本轮范围仅限本地 review 与单元测试；不执行编译、部署、功能测试、AB 或 CD；无需人工确认。
- 本 Node 仅做需求分析，不进入实现、测试或发布阶段。
- 本轮文档增量仅限 `CHANGES` 说明（补充 KotlinLexer companion object state 的新行为、
  状态结束行为、边界、兼容性示例，且不声称修改命名 companion 或其他 JVM 语言），
  不新增功能、不修改业务代码或测试。

## 依赖

- 前置：`artifacts/dev-flow/prepare/installation.json` 已满足
  （`conclusion=succeeded`，`cli.installed=true`、`cli.snapshot_supported=true`、三处 skill `installed=true`）。
- TODO 顺序：TODO-1 无依赖；TODO-2/3/4/5/7/8 依赖 TODO-1；TODO-6 依赖 TODO-1、TODO-2、TODO-5。
