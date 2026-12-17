本轮完成。变更与结果如下：

## 变更内容

**1. `pygments/lexers/jvm.py`（Kotlin 规则）**
在 `class` 状态新增规则，匿名 object/companion 的 `{` 作为 Punctuation 并退出该状态：

```python
'class': [
    (kt_id, Name.Class, '#pop'),
    # An anonymous ``object``/``companion object`` has no class name;
    # the ``{`` starts the body and ends the class header state.
    (r'\{', Punctuation, '#pop')
],
```

**2. `tests/test_regexlexer.py`（回归测试）**
新增 `test_kotlin_anonymous_companion_object`，断言 `companion object { val x = 1 }` 中 `{` 为 Punctuation、`val` 为 `Keyword.Declaration` 而非 `Name.Class`。

**3. Kotlin fixture**
新增 `tests/snippets/kotlin/test_anonymous_companion_object.txt`，覆盖类内匿名 companion 的完整标记，已验证输入与 token 值可往返、golden 输出与词法器输出一致。

**4. `CHANGES`**
在 2.21.0 的 Updated lexers 下新增 Kotlin 条目（`(#3218)` 为占位 PR 号，待确认实际编号）。

## 本地 review

- 修复前基线：`companion object { val x = 1 }` 中 `{` 被标为 `Error`、`val` 被标为 `Name.Class`；修复后 `{`→`Punctuation`、`val`→`Keyword.Declaration`、`x`→`Name.Variable`。
- 未破坏相关路径：`object { ... }`、`object : Runnable { ... }`、`interface Foo { ... }`、`class Foo { ... }` 均正常。
- 依赖与不相关行为未改动。

## UT 结果

```
命令: PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py
结果: ......   [100%]
      6 passed in 0.09s
退出码: 0
```

本轮结束。