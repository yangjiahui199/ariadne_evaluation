本轮完成。改动 review 与 UT 结果如下。

## 本轮改动 review（在上一轮基础上）

1. **`tests/test_regexlexer.py`** — 新增回归 `test_kotlin_anonymous_companion_object_next_class`：
   - 输入 `class A { companion object {} } class B\n`（空匿名 companion，紧跟下一条类声明）。
   - 断言 `''.join(...) == src`（源文本不丢失）且无任何 `Error` token。
   - 断言第二个 `class` 为 `Keyword.Declaration`、`B` 为 `Name.Class`，即下一条类声明的类名不被污染。
   - 该用例在未修复基线下的实际表现为：`class` 被吞成 `Name.Class`、`B` 变成普通 `Name`，且产生 5 个 `Error`，因此能真正拦截回归。
   - 同时为导入增加 `Error`。

2. **`tests/examplefiles/kotlin/example.kt` + `.output`** — 在含匿名 companion 的 `Country` 类之后新增 `class City(val name : String)`，golden 输出确认其 `class` → `Keyword.Declaration`、`City` → `Name.Class`，覆盖“companion 与其所在类结束后下一条声明”的真实示例。

上一轮的 `jvm.py` 修复（`class` 状态新增 `(r'\{', Punctuation, '#pop')`）与 `CHANGES` 条目保持不变。

改动仍仅限允许的 5 个文件，依赖与无关行为未变。

## UT 结果

命令：
```
PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py
```

- 退出码：`0`
- 结果：`7 passed in 0.10s`

另跑 fixture 一致性校验 `pytest -q tests/examplefiles/kotlin/example.kt`：`1 passed`（退出码 `0`）。