本轮完成。验证结论：命名 companion 的名称与普通 `class` 名称仍正确标记为 `Name.Class`，合法嵌套与结束标点未退化。无需改 `jvm.py`/`CHANGES`（此前修复已保持该行为），本轮补充回归覆盖。

## 验证结果

- `companion object Factory { … }` → `Factory` 标记为 `Name.Class`，`{`/`}` 为 Punctuation。
- `class Outer { companion object Factory {…} class Inner {…} }` → `Outer`、`Factory`、`Inner` 均为 `Name.Class`，嵌套/结束标点正常。
- `class Foo`、`class Bar`、`object Singleton`、`interface Foo` 名称均保持 `Name.Class`。
- 所有样例无 `Error` token，token 值拼接与源文本一致（roundtrip `True`）。

## 本轮变更

**1. `tests/test_regexlexer.py`（回归测试）**
新增 `test_kotlin_named_companion_object`，用完整 token 序列断言：
- 命名 companion 名称 `Factory` → `Name.Class`；
- `{` → `Punctuation`（嵌套/结束标点不退化）。

**2. Kotlin fixture**
新增 `tests/snippets/kotlin/test_named_companion_object.txt`，覆盖 `class Outer { companion object Factory { … }  class Inner { … } }`；已验证 golden 与词法器输出一致、输入往返无丢失、`Outer`/`Factory`/`Inner` 均为 `Name.Class`、无 `Error` token。

## UT 结果

```
命令: PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py
结果: ........   [100%]
      8 passed in 0.10s
退出码: 0
```

本轮结束。