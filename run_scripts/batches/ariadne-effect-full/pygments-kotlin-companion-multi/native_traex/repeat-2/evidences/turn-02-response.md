已完成本轮。改动与上游 Pygments PR #3212（issue #2525）一致，仅触及允许范围。

## 实际变更

1. **`pygments/lexers/jvm.py`** — Kotlin `'class'` 状态新增一条规则，让匿名 companion 的 `{` 结束"等待类名"状态：
   ```python
   'class': [
       (r'\{', Punctuation, '#pop'),
       (kt_id, Name.Class, '#pop')
   ],
   ```

2. **`tests/snippets/kotlin/test_anonymous_companion_object.txt`** — 新增回归 fixture（`class MyClass { companion object { ... } }` 的 golden 输出），已与 lexer 实际输出逐字校验一致。

3. **`CHANGES`** — 在 2.21.0 的 Updated lexers 下新增条目：
   `* Kotlin: Support companion objects without an explicit name (#2525)`

未改动 `tests/test_regexlexer.py`（上游该 PR 不涉及此文件；此处仅作为 UT 校验入口）。

## 本地 review

`git diff` 已核对，jvm.py 与 CHANGES 的变更与上游参考补丁一致；fixture golden 经 harness 逻辑比对为 `MATCH`。

## UT 结果

隔离依赖已准备于 `/tmp/tmp.Z2BHPsdgoP`。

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
- 结果：`10 passed in 0.12s`（9 条既有 + 1 条新增 fixture）

未执行模拟编译、部署、功能测试、AB 或 CD。本轮结束。