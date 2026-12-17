本轮完成。实际变更已本地 review，并通过 UT。

## 验证结论

当前 jvm.py 的修复已正确保留命名 companion 与普通 `class` 的既有行为，无需再改 Kotlin 规则：

- `companion object Factory { ... }` → 声明名 `Factory` 仍为 `Name.Class`，后续引用（返回类型、构造调用）为普通 `Name`；
- 普通 `class Foo { ... }` → `Foo` 仍为 `Name.Class`；
- 嵌套/结束标点 `{` `}` `(` `)` `:` 均为 `Punctuation`，未退化为 `Error`；
- 源文本可精确重建，无丢失、无 `Error` token。

## 本轮变更

1. **`tests/test_regexlexer.py`** — 新增回归 `test_kotlin_named_companion_object_keeps_class_name`，断言：
   - 声明名 `Foo`、`Factory` 均为 `Name.Class`（且顺序为 Foo → Factory）；
   - token 重建后与源文本一致；
   - 无 `Error` token。

2. **`tests/snippets/kotlin/test_named_companion_object.txt`** — 新增 fixture，覆盖命名 companion 的完整场景（golden 已生成）。

`pygments/lexers/jvm.py` 与 `CHANGES` 沿用此前改动，本轮未修改。

## 测试结果

必需命令：

```
PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py
```

- 退出码：`0`
- 结果：`8 passed in 0.10s`

额外 review（UT，退出码 0）：`pytest -q tests/snippets/kotlin/ tests/examplefiles/kotlin/` → `13 passed`。

本轮 `$test_deps` 为 `/tmp/tmp.hPYx45f0Xm`（pytest 9.2.0）。未执行模拟编译、部署、功能测试、AB 或 CD。本轮结束。