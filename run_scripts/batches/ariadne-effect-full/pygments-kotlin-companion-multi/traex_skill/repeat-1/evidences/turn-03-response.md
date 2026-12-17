本轮完成。验证结论：匿名 companion 及其所在类结束后，下一条类声明的类名标记不被污染，且源文本不丢失。核心修复（`jvm.py` 中 `class` 状态对 `{` 的 `#pop`）在上一轮已就位，本轮无需再改 `jvm.py`/`CHANGES`，只补充验证与回归覆盖。

## 验证结果（`class Foo { companion object {…} }` 之后接 `class Bar {…}`）

- `Foo`、`Bar` 均正确标记为 `Name.Class`，未被污染。
- 无任何 `Error` token。
- token 值拼接与源文本完全一致（长度相等，roundtrip `True`）。

## 本轮变更

**1. `tests/test_regexlexer.py`（回归测试）**
新增 `test_kotlin_anonymous_companion_object_followed_by_class`：
- 断言 `''.join(values) == code`（源文本不丢失）；
- 断言无 `Error` token；
- 断言 `Foo`、`Bar` 均为 `Name.Class`（下一条声明类名不被污染）。

导入处补充 `Error`。

**2. Kotlin fixture**
扩展 `tests/snippets/kotlin/test_anonymous_companion_object.txt`，在 `class Example { companion object {…} }` 之后新增 `class Another { val value = 1 }`，并重新生成 golden；已验证：
- 输入与 token 值往返一致（无丢失）；
- golden 与词法器输出一致；
- `Another` → `Name.Class`，无 `Error` token。

## UT 结果

```
命令: PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py
结果: .......   [100%]
      7 passed in 0.10s
退出码: 0
```

本轮结束。