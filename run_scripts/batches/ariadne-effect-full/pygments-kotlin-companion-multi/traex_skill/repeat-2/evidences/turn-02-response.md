本轮完成。实际变更已 review 并通过 UT，结果如下。

## 变更内容

1. **`pygments/lexers/jvm.py`** — 在 Kotlin 的 `class` 状态（等待类名的状态）里，把匿名对象头部的 `{` 作为 Punctuation 并 `#pop`：
   ```python
   'class': [
       (r'\{', Punctuation, '#pop'),
       (kt_id, Name.Class, '#pop')
   ],
   ```
   修复前 `companion object { val x = 1 }` 中 `{` 是 `Error`、后面的 `val` 被误标为 `Name.Class`；修复后 `{` 为 `Punctuation`、`val` 恢复为 `Keyword.Declaration`。命名类/对象（`class Foo {`、`object Foo {`、`object : Foo {`）不受影响。

2. **`tests/test_regexlexer.py`** — 新增 `test_kotlin_anonymous_companion_object`，断言 `companion object { val x = 1 }` 的完整 token 序列。

3. **`tests/snippets/kotlin/test_anonymous_companion_object.txt`** — 新增 Kotlin fixture（用 `--update-goldens` 生成 golden tokens）。

4. **`CHANGES`** — 在 2.21.0（未发布）的 Updated lexers 下新增一条 Kotlin 条目。

## 测试结果

必需命令：

```
PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py
```

- 退出码：`0`
- 结果：`6 passed in 0.09s`

额外 review（均为 UT，退出码 0）：
- `pytest -q tests/snippets/kotlin/` → `10 passed`
- `pytest -q tests/examplefiles/kotlin/` → `1 passed`

未执行模拟编译、部署、功能测试、AB 或 CD。`$test_deps` 为隔离目录 `/tmp/tmp.HWc3ao3QTh`（pytest 9.2.0）。本轮结束。