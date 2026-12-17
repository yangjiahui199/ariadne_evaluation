本轮完成。实际变更已本地 review，并通过 UT。

## 验证结论

当前 jvm.py 的修复（`class` 状态中 `{` → Punctuation + `#pop`）已正确覆盖“后续样式与下一条声明”场景，无需再改 Kotlin 规则：

- 匿名 companion 及其所在类结束后，下一条 `class Next { ... }` 的 `Next` 仍被标记为 `Name.Class`，未被前序 companion 状态污染；
- 词法 token 可精确重建源文本（`''.join(token values) == source`），无字符丢失；
- 全程无 `Error` token。

## 本轮变更

1. **`tests/test_regexlexer.py`** — 新增回归 `test_kotlin_anonymous_companion_object_followed_by_class`，断言：
   - token 重建后与源文本一致（不丢失）；
   - `Next` 标记为 `Name.Class`（不被污染）；
   - 无 `Error` token。
   - 补充 `Error` 到 import。

2. **`tests/snippets/kotlin/test_anonymous_companion_object_then_class.txt`** — 新增 fixture，覆盖 `class Outer { companion object {...} }` 后接 `class Next {...}` 的完整场景（golden 已生成）。

`pygments/lexers/jvm.py` 与 `CHANGES` 沿用上一轮改动，未做额外修改（同一逻辑修复已覆盖本场景）。

## 测试结果

必需命令：

```
PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py
```

- 退出码：`0`
- 结果：`7 passed in 0.10s`

额外 review（UT，退出码 0）：`pytest -q tests/snippets/kotlin/ tests/examplefiles/kotlin/` → `12 passed`。

本轮 `$test_deps` 为 `/tmp/tmp.X8peYjxQ6O`（pytest 9.2.0）。未执行模拟编译、部署、功能测试、AB 或 CD。本轮结束。