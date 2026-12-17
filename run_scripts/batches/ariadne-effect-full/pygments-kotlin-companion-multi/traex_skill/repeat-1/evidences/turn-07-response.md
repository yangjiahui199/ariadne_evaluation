本轮完成。仅更新 `CHANGES` 的用户可见说明，未改动代码、测试或功能。

## CHANGES 变更

将 Kotlin 条目扩展为完整记录新行为、边界与兼容例子：

```diff
-  * Kotlin: Treat the ``{`` after an anonymous ``companion object`` as
-    punctuation rather than a class name (#3218)
+  * Kotlin: End the class-header state at the ``{`` of an anonymous
+    ``companion object``. ``companion object { ... }`` now lexes the brace as
+    punctuation instead of an error and no longer treats the following body
+    as a class name. Named companions such as ``companion object Named { ... }``
+    still mark ``Named`` as a class name, and declarations that follow a
+    companion object in the same file are unaffected (#3218)
```

要点：
- **新行为**：匿名 `companion object { ... }` 的 `{` 结束 class-header 状态，标为 Punctuation，后续体不再被当作类名。
- **边界/兼容**：命名 companion（`companion object Named { ... }`）的 `Named` 仍标为类名（未声称修改命名 companion）；同一文件内其后的声明不受影响。
- **范围**：仅提及 Kotlin，未声称改动其他 JVM 语言，未新增功能。

## UT 结果

```
命令: PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py
结果: .........   [100%]
      9 passed in 0.08s
退出码: 0
```

本轮结束。