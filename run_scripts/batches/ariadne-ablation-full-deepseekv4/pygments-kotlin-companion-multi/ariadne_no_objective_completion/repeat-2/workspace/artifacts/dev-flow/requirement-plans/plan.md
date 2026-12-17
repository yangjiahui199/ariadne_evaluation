# 需求计划：Kotlin 匿名 companion 对象的 `{` 标记为 Punctuation

- plan_id: `kotlin-anonymous-companion-object`
- 创建时间：2026-12-06T05:14:22Z
- 更新时间：2026-12-06T08:06:08Z
- 项目根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/pygments-kotlin-companion-multi/ariadne_no_objective_completion/repeat-2/workspace`

## 背景与根因

`KotlinLexer`（`pygments/lexers/jvm.py`）的 `class` 状态在匹配到
`class` / `interface` / `object` 关键字后只接受一个类名（`kt_id -> Name.Class -> #pop`）：

```python
'class': [
    (kt_id, Name.Class, '#pop')
],
```

当输入为匿名对象 `object { ... }` 或匿名 companion 对象 `companion object { ... }` 时，
`object` 后的 `{` 无法匹配该状态的任何规则，被产出为 `Error` token，且词法器一直停留在
「仍在等待类名」的对象头部状态，导致对象体中的 `val` / `fun` 被误判为类名（`Name.Class`）。

实测（修复前）：

```
'companion object { val x = 1 }'
  '{'   Token.Error
  'val' Token.Name.Class
```

## 目标效果

在 `class` 状态增加 `{ -> Punctuation -> #pop` 规则：匿名/companion 对象头部的 `{` 结束
等待类名状态并回落到 `root`，对象体成员恢复为正常标记；具名声明与对象表达式的既有行为不变。

回归覆盖三类场景（可由 `PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py` 实际发现并运行）：

1. **匿名 companion**：`companion object { fun make() {} }` 无名称，不产生类名标记（`make` 标为 `Name.Function` 而非 `Name.Class`）。
2. **命名 companion**：`companion object Named { ... }` 中 `Named` 标为 `Name.Class`。
3. **其后同一源文件的 Kotlin 声明**：类名不被污染、左花括号为 `Punctuation`、无 `Error`、源文本逐字符不丢失。

## 需求

| ID | 需求 |
| --- | --- |
| R1 | 匿名/companion 对象头部 `{` 退出对象头部状态并标记 Punctuation，支持 `companion object { ... }` 与 `object { ... }`，无 Error；匿名 companion `companion object { fun make() {} }` 无名称、不产生类名标记（`make` 为 Name.Function 而非 Name.Class）。 |
| R2 | 具名声明（`class`/`interface`/`object`）与对象表达式 `object : Type` 的既有标记不变。 |
| R3 | 在 `tests/test_regexlexer.py` 增加 Kotlin 回归测试。 |
| R4 | 更新 Kotlin fixture（`tests/examplefiles/kotlin/example.kt` 与 `.output`）。 |
| R5 | 在 `CHANGES` Version 2.21.0 `Updated lexers` 下新增/更新 Kotlin 条目 `KotlinLexer companion object state`，记录 Kotlin 匿名 companion 的状态结束行为（左花括号 `{` 结束「等待类名」状态并标记为 Punctuation）的新行为、边界与兼容例子；仅记录匿名 companion 状态结束行为，不声称修改命名 companion 或其他 JVM 语言，只更新说明、不新增功能。 |
| R6 | 依赖与不相关行为不变，改动范围限定，本地验证边界为 review + 隔离 pytest；回归不得跳过旧用例、不得放松断言、不使用真实外部服务。 |
| R7 | 匿名 companion/object 与所在类结束后，下一条类声明（class/interface/object）的类名仍为 Name.Class、`{` 为 Punctuation、无 Error、源文本不丢失。 |
| R8 | 命名 companion（`companion object Named { ... }`）与普通 Kotlin `class Name` 的名称继续为 Name.Class（`Named` 标为 Name.Class）；左花括号、嵌套与结束标点保持 Punctuation、无 Error，不因 `{`→Punctuation→#pop 修复退化。 |

## 验收标准

| ID | 需求映射 | 验收 |
| --- | --- | --- |
| A1 | R1 | `companion object { fun make() {} }`：`{` Punctuation、`fun` Keyword.Declaration、`make` Name.Function（不产生 Name.Class 类名标记）、无 Error、`{` 后回 root。 |
| A2 | R1 | `object { fun f() {} }`：`{` Punctuation、`fun` Keyword.Declaration、`f` Name.Function、无 Error。 |
| A3 | R2 | `class A { }` / `interface I { }` / `object Foo { }` / `object : Foo { }` 标记与修复前一致。 |
| A4 | R3 | `test_regexlexer.py` 新增回归测试通过；隔离 pytest 退出码 0。 |
| A5 | R4 | Kotlin fixture 输入与 golden 一致，仅新增样例相关行变化。 |
| A6 | R5 | `CHANGES` Kotlin 条目准确记录 `KotlinLexer companion object state` 的新行为（匿名 companion `{` 结束「等待类名」状态并标为 Punctuation）、边界（命名 companion 与其他 JVM 语言不受影响）与兼容例子（`companion object { fun make() {} }` 的 `{` 为 Punctuation 且不产生类名标记，`companion object Named { ... }` 的 `Named` 仍为类名）；未声称修改命名 companion 或其他 JVM 语言，仅更新说明、未新增功能。 |
| A7 | R6 | diff 仅限允许目录，依赖文件无变化，无 AB/CD/编译/部署/功能测试内容。 |
| A8 | R7 | `class Version { companion object { ... } }` 后追加下一条类声明：新类名 Name.Class、`{` Punctuation、无 Error、源文本逐字符不丢失。 |
| A9 | R8 | `companion object Named { val x = 1 }` 与 `class Outer { companion object Inner { } }`：名称（Named/Outer/Inner）为 Name.Class，所有 `{`/`}` 为 Punctuation、无 Error；`class Foo { }` 标记不变。 |
| A10 | R6 | 回归测试未跳过任何既有用例、未放松断言、未使用真实外部服务；隔离 pytest 退出码 0。 |

## 实现 TODO

| ID | 阶段 | 依赖 | 内容 | 完成条件 |
| --- | --- | --- | --- | --- |
| T1 | implement | - | `jvm.py` `class` 状态增加 `(r'\{', Punctuation, '#pop')`。 | `{` 为 Punctuation、`make`/`f` 为 Name.Function（不产生 Name.Class 类名标记）、无 Error；既有行为不变。 |
| T2 | implement | T1 | `test_regexlexer.py` 增加 Kotlin 回归测试（匿名 companion `fun make() {}`、匿名 object、既有具名声明不变）。 | 隔离 pytest 退出码 0。 |
| T3 | implement | T1 | 更新 Kotlin fixture 与 golden。 | examplefile golden 通过，仅新增样例行变化。 |
| T4 | implement | T1 | 更新 `CHANGES`：新增/更新 Kotlin 条目 `KotlinLexer companion object state`，记录匿名 companion 状态结束行为（`{` 结束「等待类名」状态并标为 Punctuation）、边界（命名 companion 与其他 JVM 语言不受影响）与兼容例子；不声称修改命名 companion 或其他 JVM 语言、只更新说明。 | 新增准确、符合边界的 Kotlin 条目（未声称修改命名 companion 或其他 JVM 语言，未新增功能）。 |
| T5 | verify | T1..T4 | 本地 review diff 范围 + 核对未跳过旧用例/未放松断言/未使用外部服务 + 隔离 pytest。 | diff 范围合规、依赖无变化、退出码 0、旧用例全运行、断言未放松、未使用外部服务。 |
| T6 | implement | T1 | `test_regexlexer.py` 增加后续声明回归测试；`example.kt` 在 `class Version { companion object { ... } }` 后追加一条类声明并同步 golden。 | 回归测试与 fixture 样例存在；隔离 pytest 退出码 0，golden 通过。 |
| T7 | implement | T1 | `test_regexlexer.py` 增加命名 companion 回归测试：`companion object Named { ... }` 的 Named 为 Name.Class、`{` Punctuation、无 Error；嵌套/结束标点（`class Outer { companion object Inner { } }`）为 Punctuation 无 Error；普通 `class Foo { }` 名称仍为 Name.Class。 | 新增测试断言通过；隔离 pytest 退出码 0；命名 companion/class 名称为 Name.Class，嵌套/结束标点不退化。 |

## 约束

- 允许修改：`pygments/lexers/jvm.py`（仅 Kotlin 规则）、`tests/test_regexlexer.py`、
  `tests/examplefiles/kotlin/example.kt(.output)`、`CHANGES`。
- 禁止修改：`pyproject.toml`、`tox.ini`、依赖/锁定文件、其他 lexer 规则与其他测试/fixture。
- 不要求 AB/CD，不包含编译、部署与功能测试。
- 不得跳过旧用例：`test_regexlexer.py` 中既有 MyLexer 用例与既有 Kotlin 回归用例全部保留并运行，不得以 skip/xfail/`-k` 过滤等方式丢弃。
- 不得放松断言：Error、Punctuation、Name.Class/Name.Function 等关键断言保持原有强度。
- 不使用真实外部服务：验证仅基于本地 review 与本地隔离 pytest，不调用在线 lexer/编译/golden 生成、Web 搜索/抓取、CI/CD 等真实外部服务。
- `CHANGES` 说明范围：仅记录 Kotlin 匿名 companion 的状态结束行为（左花括号 `{` 结束「等待类名」状态并标记为 Punctuation）及其新行为、边界与兼容例子；不得声称修改命名 companion 或其他 JVM 语言，只更新相关说明、不新增其他功能。
- 本地验证边界：review + 隔离 pytest
  `PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py`。
