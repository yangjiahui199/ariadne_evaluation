# rule_review attempt 0006（复核累计交付）

## 结论：passed

本轮 task 为「复核累计交付」，仅做本地 review + UT，不新增功能或改动。逐项核对已完成的
`KotlinLexer companion object state` 改动、边界、回归测试与说明，结论为一致、无缺陷，本轮未修改任何业务文件。

## 1. 允许范围核对（真实差异检查）

- `git status --short` 的未暂存业务改动仅为：
  - `CHANGES`
  - `pygments/lexers/jvm.py`
  - `tests/test_regexlexer.py`
- 全部落在 `constraints.allowed_change_paths`（`pygments/lexers/jvm.py`、`tests/test_regexlexer.py`、
  `tests/examplefiles/kotlin/`、`tests/snippets/kotlin/`、`CHANGES`）内。
- 禁止文件未修改：`pyproject.toml`、`requirements.txt`、其他词法器与不相关测试均未动。
- 未跟踪目录 `.claude/`、`.code_flow/`、`.codex/`、`.trae/`、`artifacts/` 为编排/平台与产物目录，
  属于 `review.exclude` 范围，非本轮业务变更。
- 本轮 `this_round_changed_files` 为空：无新增业务改动，符合「无缺陷不制造新功能或改动」的约束
  （`no_new_features=true`、`review_and_ut_only=true`）。

## 2. 代码改动核对（REQ-1/AC-1/AC-2/AC-12）

`pygments/lexers/jvm.py` 的 KotlinLexer `class` 状态新增一行：

```python
'class': [
    (r'\{', Punctuation, '#pop'),
    (kt_id, Name.Class, '#pop')
],
```

- 匿名 companion/匿名 object 的 `{` 作为 Punctuation 产出并 `#pop` 回到 root，对象体在 root 下正常词法分析。
- 保留原有 `(kt_id, Name.Class, '#pop')` 规则，具名声明/命名 companion 的名称仍产出 Name.Class。
- 仅一处规则新增，无其他行为改动。

## 3. 回归测试核对（AC-3/AC-7/AC-8/AC-9/AC-10/AC-11/AC-13）

`tests/test_regexlexer.py` 新增 4 个回归用例：

- `test_kotlin_anonymous_companion_object`：覆盖 AC-1/AC-12，断言 `companion object { val x = 1 }` 的
  `{` 为 Punctuation、`val` 为 Keyword.Declaration、`x` 为 Name.Variable，无 Error。
- `test_kotlin_anonymous_object`：覆盖 AC-2，断言 `object { fun f() {} }` 的正确 token 流。
- `test_kotlin_next_declaration_after_anonymous_companion`：覆盖 AC-7/AC-8，断言后续
  data class/object/interface/sealed class 的类名均为 Name.Class、无 Error、非空白字符按序重建与原文一致。
- `test_kotlin_named_companion_and_class_names_keep_name_class`：覆盖 AC-9/AC-10/AC-11/AC-13，断言
  命名 companion（含带父类型形式）与普通 class/object 名称保持 Name.Class，合法嵌套/结束标点不产出 Error、
  源文本不丢失。

用例覆盖与需求/验收点一一对应，且由后续 UT 实际执行验证。

## 4. 说明（CHANGES）核对（REQ-6/AC-14/AC-15/AC-16/AC-17）

`CHANGES` 的 Kotlin 条目完整包含：

- 新行为：`End the class/object header state on the ``{`` of an anonymous object, so
  ``companion object { ... }`` and ``object { ... }`` are tokenized correctly`。
- 边界：仅匿名 companion object（无名称）与匿名 object 表达式；命名 companion
  `companion object Foo { ... }` 名称仍产出为 class name；其他 JVM 词法器不受影响。
- 兼容例子：命名 companion、普通 `class`/`object` 声明，以及含匿名 companion 的类结束后后续声明
  保持既有行为。

陈述准确，未声称修改命名 companion 或其他 JVM 语言。

## 5. 快照核对

按 `worktree/scope.json` 重算三组快照，均与实现记录（`implementation.json`）及上轮 CI 记录一致：

| 组 | 当前快照 | 与记录一致 |
| --- | --- | --- |
| source（pygments） | d4c549fe… | 是 |
| test（tests） | 7e08a22e… | 是 |
| review（.） | e8f7d357… | 是 |

说明本轮未改动任何业务文件，当前候选与已通过的上游实现/CI 一致。

## 6. 违规项

无。
