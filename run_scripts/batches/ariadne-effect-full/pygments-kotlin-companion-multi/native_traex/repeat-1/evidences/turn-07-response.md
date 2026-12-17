本轮完成。改动 review 与 UT 结果如下。

## 本轮改动 review（仅 `CHANGES`）

将 Kotlin 条目由单行扩展为带行为、边界与兼容例子的说明：

```
  * Kotlin: Support companion objects without an explicit name (#2525). The
    ``{`` of an anonymous ``companion object { ... }`` now ends the state that
    expects a class name, so the tokens after it are no longer treated as one;
    named companions (``companion object Named { ... }``) keep ``Named`` as a
    class name.
```

要点：
- 记录了匿名 companion 的**状态结束行为**：`{` 结束“等待类名”状态，后续 token 不再被当作类名。
- 说明了**边界/兼容**：命名 companion（`companion object Named { ... }`）仍将 `Named` 标为类名——是“保持不变”的陈述，未声称修改命名 companion。
- 未提及其他 JVM 语言，符合“不声称修改命名 companion 或其他 JVM 语言”。
- 仅更新说明文字，未新增功能或改动代码。

其余文件（`jvm.py`、`test_regexlexer.py`、Kotlin fixture）本轮未再改动。

## UT 结果

命令：
```
PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py
```

- 退出码：`0`
- 结果：`11 passed in 0.09s`