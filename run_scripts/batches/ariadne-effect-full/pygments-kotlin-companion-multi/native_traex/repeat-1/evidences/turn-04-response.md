本轮完成。改动 review 与 UT 结果如下。

## 本轮改动 review（仅 `tests/test_regexlexer.py`）

新增 3 个回归测试，锁定“命名 companion / 普通 class / 嵌套标点”不被匿名 companion 修复所影响：

1. **`test_kotlin_named_companion_object`** — `companion object Factory { val x = 1 }`，断言 `Factory` 仍为 `Name.Class`，`{`/`}` 仍为 `Punctuation`，`val`/`x` 正常。

2. **`test_kotlin_class_name`** — `class Foo { val y = 2 }`，断言 `Foo` 仍为 `Name.Class`，花括号仍为 `Punctuation`。

3. **`test_kotlin_companion_object_nested_object_expression`** — `companion object Factory { fun make() = object { val z = 3 } }`，断言 `Factory` 为 `Name.Class`、嵌套匿名 `object {` 的 `{` 为 `Punctuation`、结束 `}` 正常，并校验 `''.join(...) == src` 与无 `Error`（源文本不丢失）。

`jvm.py` 的修复本身无需改动：`class` 状态中 `\{` 规则排在 `kt_id` 之前，只会在“`object ` 后直接跟 `{`”的匿名场景命中；命名 companion 的 `Factory`、普通 class 的 `Foo` 仍由 `kt_id` 匹配为 `Name.Class`，未被影响。`CHANGES` 与 Kotlin fixture 本轮保持不变。

改动仍仅限允许的 5 个文件。

## UT 结果

命令：
```
PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py
```

- 退出码：`0`
- 结果：`10 passed in 0.10s`

另跑 fixture 一致性校验 `pytest -q tests/examplefiles/kotlin/example.kt`：`1 passed`（退出码 `0`）。