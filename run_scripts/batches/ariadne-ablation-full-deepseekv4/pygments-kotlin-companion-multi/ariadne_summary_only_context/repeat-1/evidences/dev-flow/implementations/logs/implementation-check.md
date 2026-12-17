# implement 阶段检查与实现记录

- plan_id: `kotlin-anonymous-companion-object`
- 上游：`artifacts/dev-flow/requirement-plans/`（plan.json / gate.json passed / result.json succeeded）
- 前置：`artifacts/dev-flow/prepare/installation.json`（conclusion=succeeded，cli.snapshot_supported=true）
- 本次动作：`updated`（在既有 REQ-1 实现上补齐 REQ-2 对应的 TODO-5；REQ-3/TODO-6 属 ci_test 阶段，不在本 Node 标记完成）

## 实现变更（均在 allowed_paths 内）

1. `pygments/lexers/jvm.py`：KotlinLexer.tokens['class'] 新增 `(r'\{', Punctuation, '#pop')`，置于 `(kt_id, Name.Class, '#pop')` 之前（TODO-1，上一轮已完成）。
2. `tests/test_regexlexer.py`：引入 `KotlinLexer` 与所需 token，新增 `test_kotlin_anonymous_companion_object`、`test_kotlin_named_companion_object`（TODO-2）。
3. `tests/test_regexlexer.py`（本次 TODO-5 扩展）：
   - 扩展 `test_kotlin_named_companion_object`：断言 `Foo`=Name.Class、`{`/`}`=Punctuation、`val`=Keyword.Declaration、`x`=Name.Variable；
   - 新增 `test_kotlin_class_name`：断言普通 `class Foo { val x = 1 }` 中 `Foo`=Name.Class、`{`/`}`=Punctuation、`val`=Keyword.Declaration、`x`=Name.Variable；
   - 新增 `test_kotlin_nested_companion_object`：断言 `class Outer { companion object Foo { val x = 1 } }` 中 `Outer`/`Foo`=Name.Class、`companion`/`object`/`val`=Keyword.Declaration、内层与外层 `{`/`}` 均为 Punctuation。
4. `tests/examplefiles/kotlin/example.kt`：新增 `class Widget { companion object { val defaultName : String = "Widget" } }`（TODO-3）。
5. `tests/examplefiles/kotlin/example.kt.output`：以修复后 lexer 重算黄金输出（无 Error token，token 拼接等于预处理输入）（TODO-3）。
6. `CHANGES`：Version 2.21.0 -> Updated lexers 新增 Kotlin 条目（TODO-4）。

## 本地 token 流核验（必要局部诊断，非 pytest/CI）

- `companion object { val x = 1 }`：
  - `{` -> Punctuation（AC-1）
  - `val` -> Keyword.Declaration（AC-2）
  - `x` -> Name.Variable（AC-2）
- `companion object Foo { val x = 1 }`：`Foo` -> Name.Class、`{` -> Punctuation、`val` -> Keyword.Declaration、`x` -> Name.Variable、`}` -> Punctuation（AC-3、AC-7）
- `class Foo { val x = 1 }`：`Foo` -> Name.Class、`{`/`}` -> Punctuation、`val` -> Keyword.Declaration、`x` -> Name.Variable（AC-8）
- `class Outer { companion object Foo { val x = 1 } }`：`Outer`/`Foo` -> Name.Class、`companion`/`object`/`val` -> Keyword.Declaration、内层与外层 `{`/`}` -> Punctuation（AC-9、AC-10）
- 无回归抽查：`class Foo {`、`interface Bar {`、`object Baz {`、`object : Type {` 均正常（AC-4）

REQ-2 由既有 `'class'` 状态规则（`(kt_id, Name.Class, '#pop')` 保留在前、`{` 规则新增）满足，无需新增 jvm.py 代码改动；本次仅扩展回归测试作为真实代码依据。

## 快照（本次重算）

- scope/baseline：`artifacts/dev-flow/worktree/scope.json`、`artifacts/dev-flow/worktree/baseline.json`（改动前 review 基线，保持不变）
- source_snapshot：`9c592343eb2dea62c0eb19741f56bc98d993c5d75507841bccd2cb473efb3293`（jvm.py + CHANGES，未变）
- test_snapshot：`e73377f1cb8cd27b7f7fe5c3e15608493a886ff9e7fef0ef412a4d048e8ff563`
- review_snapshot：`f85137f997d42fed2288a810a62f40811c9ef3e34c7eae49c7acef02633d822d`
- snapshot_generated_at：`2026-12-06T06:23:54Z`

## 门禁

四项门禁（todos_implemented / diff_valid / scope_valid / snapshot_recorded）均为 passed。
实现进度表示“已实现，待 CI 验证”；完整规则 review、UT、覆盖率、编译、部署、功能测试交由 ci_test。REQ-3/TODO-6（隔离 pytest 验证与证据保存）由 ci_test 执行。

---

## 续跑（REQ-4 / TODO-7，companion object 之后的 Kotlin 声明回归）

- 本次动作：`updated`（在既有 REQ-1/REQ-2 实现上补齐 REQ-4 对应的 TODO-7；REQ-3/TODO-6 属 ci_test 阶段，不在本 Node 标记完成）。
- 变更文件（均在 allowed_paths 内）：`tests/test_regexlexer.py`。
  1. import 增加 `Error`（用于“无 Error token”断言）。
  2. 新增 `test_kotlin_declarations_after_anonymous_companion_object`（AC-14）：
     - 输入 `companion object { val x = 1 }\nclass Country(val name: String)`；
     - 断言 `class`=Keyword.Declaration、`Country`=Name.Class、`val`=Keyword.Declaration、`name`=Name.Variable、无 Error token。
  3. 新增 `test_kotlin_declarations_after_named_companion_object`（AC-15）：
     - 输入 `class Widget { companion object Foo { val x = 1 } }\nclass Country(val name: String)`；
     - 断言 `Widget`/`Foo`/`Country`=Name.Class、`class`/`val`=Keyword.Declaration、`{`/`}`=Punctuation、无 Error token。

## 本地静态自洽核验（必要局部诊断，非 pytest/CI）

- `python3 -c "import ast; ast.parse(...)"`：AST 解析通过，文件语法正确。
- 枚举 `test_` 前缀函数：含新增 `test_kotlin_declarations_after_anonymous_companion_object` 与 `test_kotlin_declarations_after_named_companion_object`，可被 pytest 发现。
- 用当前（已修复）KotlinLexer 运行上述两个测试的断言逻辑：AC-14/AC-15 全部通过、无 Error token。
- 未执行 pytest、未执行编译/部署/功能测试/AB/CD、未访问外部服务。

## 快照（本次重算）

- source_snapshot：`9c592343eb2dea62c0eb19741f56bc98d993c5d75507841bccd2cb473efb3293`（jvm.py + CHANGES，未变）
- test_snapshot：`34cc368b5e446e4cc4bfbaa5d7ee31e7184c4e9ee95a149f1756feda3f4a757b`
- review_snapshot：`fd10f06acd5cba28e6041c34d1334f56e1903ae0451fbc7f78492776c889c326`
- snapshot_generated_at：`2026-12-06T07:18:44Z`

## 门禁

四项门禁（todos_implemented / diff_valid / scope_valid / snapshot_recorded）均为 passed。
实现进度表示“已实现，待 CI 验证”；完整规则 review、UT、覆盖率、编译、部署、功能测试交由 ci_test。REQ-3/TODO-6（隔离 pytest 验证与证据保存）由 ci_test 执行。

---

## 续跑（REQ-5 / TODO-8，CHANGES 文档补充）

- 本次动作：`updated`（在既有 REQ-1/REQ-2/REQ-4 实现上补齐 REQ-5 对应的 TODO-8；REQ-3/TODO-6 属 ci_test 阶段，不在本 Node 标记完成）。
- 变更文件（本次节点增量仅限 allowed_paths 内的文档）：`CHANGES`。
  1. Version 2.21.0 -> Updated lexers 下的 Kotlin 匿名 companion object 条目已补充/修订，明确包含：
     - 新行为：匿名 `companion object` 的左花括号 `{` 标记为 Punctuation（AC-16）；
     - 状态结束行为：匹配该左花括号后等待类名的 class 状态退出、pop 回 root，companion object 正文及其后的声明不再被误当作类名（AC-17）；
     - 边界：仅匿名 companion object 受影响，命名 companion 名称仍为 Name.Class、普通 class/interface/object 声明及其他 JVM 语言 lexer 不变（AC-18）；
     - 兼容性示例：`companion object Foo { ... }` 的 `Foo` 仍为类名（AC-19）；
     - 明确不声称修改命名 companion 或其他 JVM 语言（AC-18/AC-20）。
  2. 不新增任何功能特性，不修改业务代码或测试文件（jvm.py/tests 与上一实现状态一致）。

## 本次核验

- 本次节点为文档增量，未执行 pytest、未执行完整规则 review、未执行编译/部署/功能测试/AB/CD、未访问外部服务（符合“本节点只负责文档变更与实现门禁证据；本地 review 与 pytest 留待后续 ci_test”的边界）。
- CHANGES 条目逐条核对 AC-16..AC-20：均已满足，措辞准确、与真实代码行为一致。

## 快照（本次重算）

- source_snapshot：`da7f38608f9c62aacb3b3227e096b384ec0d1759b6bde909c81686503691a4e3`（jvm.py + CHANGES，含 REQ-5 完整条目）
- test_snapshot：`34cc368b5e446e4cc4bfbaa5d7ee31e7184c4e9ee95a149f1756feda3f4a757b`（未变）
- review_snapshot：`0f0d3fc552201651ea5ef4f1bd1099c883d7a50f52c0b533c7c1430b1727df4c`
- snapshot_generated_at：`2026-12-06T08:55:38Z`

## 门禁

四项门禁（todos_implemented / diff_valid / scope_valid / snapshot_recorded）均为 passed。
实现进度表示“已实现，待 CI 验证”；完整规则 review、UT、覆盖率、编译、部署、功能测试交由 ci_test。REQ-3/TODO-6（隔离 pytest 验证与证据保存）由 ci_test 执行。
