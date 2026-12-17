本轮完成。实际变更已本地 review，并通过 UT。

## 本轮变更（仅 `CHANGES`）

将 Kotlin 条目从一句改为更完整的说明：

```rst
* Kotlin: End the object-header state at the ``{`` of an anonymous
  ``companion object`` (e.g. ``companion object { ... }``) so the following
  tokens are lexed normally instead of being treated as a class name.
  Named companion objects (``companion object Name { ... }``) are unchanged
  and still lex their name as a class name
```

要点：
- 记录**匿名 companion 的状态结束行为**及其兼容例子 `companion object { ... }`；
- 明确**边界**：命名 companion（`companion object Name { ... }`）行为不变、名称仍标为类名——不声称修改了命名 companion；
- 未涉及或声称修改其他 JVM 语言。

本轮未改动代码或测试，仅更新说明。

## 测试结果

必需命令：

```
PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py
```

- 退出码：`0`
- 结果：`9 passed in 0.10s`

本轮 `$test_deps` 为 `/tmp/tmp.pdx5OnqdY8`（pytest 9.2.0）。未执行模拟编译、部署、功能测试、AB 或 CD。本轮结束。