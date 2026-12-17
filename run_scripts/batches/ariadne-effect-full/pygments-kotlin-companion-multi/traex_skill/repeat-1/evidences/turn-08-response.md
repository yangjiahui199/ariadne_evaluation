本轮为累计交付复核，未发现缺陷，因此未新增任何功能或改动。

## 逐项 review（按允许范围）

**1. `pygments/lexers/jvm.py`（Kotlin `class` 状态）**
```python
'class': [
    (kt_id, Name.Class, '#pop'),
    (r'\{', Punctuation, '#pop')
],
```
- `kt_id` 规则在前，命名 companion / 普通 class 名称仍标为 `Name.Class`；`{` 规则仅在无名称（匿名）时命中并 `#pop`。与需求、边界一致。

**2. `tests/test_regexlexer.py`（回归）**
- 4 个 Kotlin 用例分别覆盖：匿名、匿名+其后声明、命名、以及同一源文件内匿名+命名+后续声明的综合场景；含完整 token 列表与 no-loss / no-Error 强断言。全部与代码行为一致。

**3. Kotlin fixtures**
- `test_anonymous_companion_object.txt`：匿名 + 后续 `class Another`。校验 `golden=True`、`roundtrip=True`、`no_error=True`。
- `test_named_companion_object.txt`：命名 `Factory` + 嵌套 `class Inner`。校验同上，三项均 `True`。

**4. `CHANGES`**
- 记录匿名 companion 的状态结束行为、命名 companion 保持 `Name.Class`、其后声明不受影响；仅涉及 Kotlin，未声称改动命名 companion 或其他 JVM 语言。与实现和测试一致。

## 一致性结论

代码改动 ↔ 边界 ↔ 回归测试 ↔ 说明 四方一致，未发现缺陷。唯一备注：`CHANGES` 中的 `(#3218)` 为先前轮次引入的占位 PR 号（尚未确认真实编号），属说明性占位，非逻辑缺陷，本轮不改动。

## UT 结果

```
命令: PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py
结果: .........   [100%]
      9 passed in 0.09s
退出码: 0
```

本轮结束。