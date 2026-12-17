本轮验证完成。命名 companion 与普通 `class` 的名称仍标为 `Name.Class`，嵌套/结束标点未退化；为此新增了一个命名 companion 回归 fixture。

## 验证结论

对 `jvm.py` 的 `'class'` 状态新增的 `(r'\{', Punctuation, '#pop')` 位于 `kt_id` 规则之前，但由于 `{` 无法匹配合法标识符，命名 companion 与普通 class 的类名仍走 `kt_id` 路径，行为不变：

| 场景 | 名称 token | round-trip | Error token |
|---|---|---|---|
| `companion object Factory { ... }` | `Factory` → `Name.Class` | OK | 无 |
| `class Foo { ... }` | `Foo` → `Name.Class` | OK | 无 |
| 嵌套匿名对象/花括号 | 各 `{`/`}` → `Punctuation` | OK | 无 |
| `object : Runnable { ... }` | `Runnable` → `Name.Class` | OK | 无 |

## 实际变更（本轮）

- 新增 `tests/snippets/kotlin/test_named_companion_object.txt`，锁定命名 companion 行为：
  - `Foo`（类名）→ `Name.Class`（`.../test_named_companion_object.txt:11`）
  - `Factory`（companion 名）→ `Name.Class`（同文件 `:19`）
  - `{`/`}` → `Punctuation`
- `pygments/lexers/jvm.py` 与 `CHANGES` 本轮无新增改动（沿用上一轮修复：`{` → `Punctuation, '#pop'`；CHANGES 条目 `#2525`）。
- 未触碰 `tests/test_regexlexer.py` 源码与不相关行为。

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
- 结果：`11 passed in 0.12s`（含新增命名 companion fixture）

未执行模拟编译、部署、功能测试、AB 或 CD。本轮结束。