本轮验证完成。核心结论：匿名 companion 与其所在类结束后，下一条类声明的类名正确标记为 `Name.Class`（未被污染），且源文本逐字符 round-trip 无损。

## 验证内容

将回归 fixture 扩展到覆盖"下一条声明"场景：

```
class MyClass {
    companion object {
        fun create(): MyClass = MyClass()
    }
}

class MyOtherClass {
    fun create(): MyOtherClass = MyOtherClass()
}
```

关键断言点：
- `MyOtherClass`（第二条类声明的类名）→ `Name.Class`（`tests/snippets/kotlin/test_anonymous_companion_object.txt:48`），未被 companion 的 `{` 状态污染。
- `fun create` → `Name.Function`，类型/值 `MyOtherClass` → `Name`，各 token 均正常。
- 源文本 round-trip：`--update-goldens` 时 harness 已断言 `output == input`，通过。

## 本地 review（实际变更）

- `pygments/lexers/jvm.py`：`'class'` 状态新增 `(r'\{', Punctuation, '#pop')`，置于 `kt_id` 规则之前。
- `tests/snippets/kotlin/test_anonymous_companion_object.txt`：新增 fixture，并在本轮扩展为含后续 `class MyOtherClass` 声明，golden 由 `--update-goldens` 生成。
- `CHANGES`：新增条目 `* Kotlin: Support companion objects without an explicit name (#2525)`。

未触碰 `tests/test_regexlexer.py`（仅作为 UT 入口），也未改动依赖与不相关行为。

## UT 结果

隔离依赖目录：`/tmp/tmp.Z2BHPsdgoP`

命令：
```
PYTHONPATH=".:/tmp/tmp.Z2BHPsdgoP" python3 -m pytest -q tests/test_regexlexer.py
```
- 退出码：`0`
- 结果：`5 passed in 0.02s`

补充校验（review 用）：
```
PYTHONPATH=".:/tmp/tmp.Z2BHPsdgoP" python3 -m pytest -q tests/snippets/kotlin/
```
- 退出码：`0`
- 结果：`10 passed in 0.13s`

未执行模拟编译、部署、功能测试、AB 或 CD。本轮结束。