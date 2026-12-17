# implement 实现记录

- 时间：2026-12-06T06:27:59Z（T6/R7/A8 增量；首轮 T1-T5 见 2026-12-06T05:28:37Z 记录）
- plan_id：kotlin-anonymous-companion-object
- implementation_action：updated（在既有 T1-T5 实现上完成 T6 增量）
- 状态：已实现，待 CI 验证

## 本轮新增完成 TODO（stage=implement）

- T6：tests/test_regexlexer.py 新增回归测试 test_kotlin_following_declaration_after_anonymous_companion，对 `class Version { companion object { val current = 1 } }` 后紧跟 `class Build { val version = Version.current }` 断言：类名 Build 为 Name.Class、`{` 为 Punctuation、无 Error，且 token 流逐字符覆盖全部输入源文本。tests/examplefiles/kotlin/example.kt 在既有 `class Version { companion object { ... } }` 之后追加 `class Build { val version = Version.current }` 并同步 .output golden。

## 既有完成 TODO（保持不变）

- T1：pygments/lexers/jvm.py KotlinLexer `class` 状态新增 `(r'\{', Punctuation, '#pop')`，匿名/companion 对象头部 `{` 结束等待类名状态并标记为 Punctuation。
- T2：tests/test_regexlexer.py 新增匿名 companion、匿名 object、具名声明不回归测试。
- T3：tests/examplefiles/kotlin/example.kt 追加 `class Version { companion object { ... } }` 样例并同步 golden。
- T4：CHANGES Version 2.21.0 Updated lexers 新增 Kotlin 条目（准确描述该修复，T6 无需补充）。

## 未完成（留给后续阶段）

- T5（verify）：完整规则 review 与隔离 pytest，由后续 ci_test 执行，本节点未完成、未标记。

## 本地诊断（非全套 CI）

- 隔离 pytest：`PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py` -> 9 passed, exit 0（pytest 9.2.0）。
- examplefile golden：`--update-goldens` 重新生成 example.kt.output 并校验 token 串接 == 预处理输入，随后 `pytest tests/examplefiles/kotlin/example.kt` 通过（golden 与输入一致）；golden 仅追加 Build 相关行，既有行不变。
- 直接核验：`class Build { val version = Version.current }` 中 Build 为 Name.Class、`{` 为 Punctuation、无 Error、token 流覆盖全部源文本。

# implement 实现记录（R5/A6/T4 说明更新增量）

- 时间：2026-12-06T08:17:53Z（R5/A6/T4 说明更新；T1-T7 见更早记录）
- plan_id：kotlin-anonymous-companion-object
- implementation_action：updated（在既有 T1-T7 实现上完成 R5/A6/T4 的 CHANGES 说明更新）
- 状态：已实现，待 CI 验证

## 本轮新增完成 TODO（stage=implement）

- T4（R5/A6）：CHANGES Version 2.21.0 `Updated lexers` 的 Kotlin 条目 `KotlinLexer companion object state` 补充新行为、边界与兼容例子：
  - 新行为：匿名 object/companion object 的左花括号 `{` 结束「等待类名」状态并标记为 Punctuation，后续成员在 root 状态标记。
  - 边界：命名 companion `companion object Named { ... }` 中 `Named` 仍为类名，其他 JVM 语言不受影响。
  - 兼容例子：`companion object { fun make() {} }` 中 `{` 为 Punctuation 且不产生类名标记；`companion object Named { ... }` 中 `Named` 仍为 Name.Class。
  - 仅记录匿名 companion 的状态结束行为，未声称修改命名 companion 或其他 JVM 语言，未新增功能。

## 既有完成 TODO（保持不变）

- T1：pygments/lexers/jvm.py KotlinLexer `class` 状态新增 `(r'\{', Punctuation, '#pop')`。
- T2/T6/T7：tests/test_regexlexer.py 新增匿名 companion/object、具名声明不回归、后续声明、命名 companion 回归测试。
- T3/T6：tests/examplefiles/kotlin/example.kt(.output) 追加 companion 样例与后续类声明并同步 golden。

## 未完成（留给后续阶段）

- T5（verify）：完整规则 review 与隔离 pytest，由后续 ci_test 执行，本节点未完成、未标记。

## 本地诊断（非全套 CI）

- 本节点仅完成 CHANGES 说明更新与本地 review；隔离 pytest 不执行（属 ci_test）。
- 清理 pytest 生成的 __pycache__/.pytest_cache/.coverage 后重算快照：source=21cb4710...（不变）、test=89d618de...、review=07f2c7e6...。
