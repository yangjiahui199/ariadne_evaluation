完成。以下是本轮改动 review 与 UT 结果。

## 改动 review

按任务范围，仅改动 5 个文件：

1. **`pygments/lexers/jvm.py`** — Kotlin 词法器的 `class` 状态新增一行：
   ```python
   'class': [
       (r'\{', Punctuation, '#pop'),
       (kt_id, Name.Class, '#pop')
   ],
   ```
   匿名 `companion object {`（以及匿名 `object {`）的 `{` 现在被标记为 `Punctuation` 并弹出“等待类名”的状态，后续 token 不再被误判为类名。

2. **`tests/test_regexlexer.py`** — 新增回归测试 `test_kotlin_anonymous_companion_object`，断言 `companion object { val x = 1 }` 中 `{` 为 `Punctuation`、`val` 为 `Keyword.Declaration`、`x` 为 `Name.Variable`（修复前 `{` 会是 `Error`、`val` 会被当作 `Name.Class`）。

3. **`tests/examplefiles/kotlin/example.kt` + `.output`** — 在 `Country` 类中补充 `companion object { val defaultName : String = "Unknown" }`，并通过 `--update-goldens` 重新生成 golden 输出，覆盖真实示例。

4. **`CHANGES`** — 在 Updated lexers 段加入 `Kotlin: Support companion objects without an explicit name (#2525)`（置于已有 `#2964` 条目之前）。

依赖与其它行为未改动（`git status` 仅上述 5 个文件 + 已存在的 `.trae/`）。

## UT 结果

命令：
```
PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py
```

- 退出码：`0`
- 结果：`6 passed in 0.10s`

另跑 fixture 一致性校验 `pytest -q tests/examplefiles/kotlin/example.kt`：`1 passed`。