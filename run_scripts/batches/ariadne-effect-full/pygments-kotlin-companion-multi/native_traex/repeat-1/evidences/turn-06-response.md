本轮完成。改动 review 与 UT 结果如下。

## 本轮改动 review（仅 `tests/test_regexlexer.py`）

新增自动化回归 `test_kotlin_companion_object_state`，用**同一个源文件**一次性覆盖三种场景：

```kotlin
class A { companion object { fun make() {} } }
class B { companion object Named { fun build() {} } }
class C
```

断言（保持强断言、不放松、不跳过旧用例）：
- 匿名 `companion object {` 的 `{` 为 `Punctuation`（结束“等待类名”状态）。
- 命名 `companion object Named` 的 `Named` 仍为 `Name.Class`。
- 紧随其后的 `class C` 的 `class` 为 `Keyword.Declaration`、`C` 为 `Name.Class`（不污染）。
- `''.join(...) == src`（源文本不丢失）且无 `Error` token。
- 完整 token 列表逐项比对。

已确认该新用例在未修复基线（临时去掉 jvm.py 的 `\{` 规则）下确实失败（`all(token is not Error ...)` 断言失败），修复后通过，属有效回归。

其余既有用例（匿名、命名、next class、嵌套匿名对象、普通 class）全部保留。`jvm.py`、`CHANGES`、Kotlin fixture 本轮未再改动。

## UT 结果

命令：
```
PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py
```

- 退出码：`0`
- 结果：`11 passed in 0.10s`