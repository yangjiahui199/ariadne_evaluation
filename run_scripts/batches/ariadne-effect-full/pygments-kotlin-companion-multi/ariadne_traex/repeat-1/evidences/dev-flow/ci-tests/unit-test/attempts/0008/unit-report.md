# Unit Test — attempt 0008（第 2 轮，编译后复验）

## 结论

**passed**：本地 `python3 -m compileall -q pygments/lexers/jvm.py` 成功（退出码 0）后，以隔离依赖（pytest 9.2.0）再次运行 `PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py`，退出码 **0**，结果 **8 passed**；三个 Kotlin 回归均被收集并执行，无 skip/xfail、无断言放松、无真实外部服务。

## 命令与结果

```bash
PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py
```

- 退出码：`0`
- 结果：`8 passed`（8 passed in 0.10s）
- 隔离依赖目录（`$test_deps`）：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/pygments-kotlin-companion-multi/ariadne_traex/repeat-1/.runtime/tmp/tmp.j4gnFUTN8g`
- pytest 版本：`9.2.0`

## 回归收集与执行核对

`pytest -v -rA` 实测收集 8 项，8 项全部 PASSED，无 SKIPPED / XFAILED：

| 回归 | 断言 | 结果 |
| --- | --- | --- |
| `test_kotlin_anonymous_companion` | `{` → `Punctuation`；`val` → `Keyword.Declaration` | PASSED |
| `test_kotlin_named_companion_and_class_names` | `Greeter`/`Foo`/`Address` → `Name.Class`；标点 → `Punctuation`；拼接 == 源文本 | PASSED |
| `test_kotlin_next_class_after_anonymous_companion` | `class` → `Keyword.Declaration`、`Address` → `Name.Class`；拼接 == 源文本 | PASSED |

## 覆盖率

覆盖率已在第 1 轮（attempt 0007）以 coverage.py 7.17.5 实测并记录：pygments 全包 line/statement 5.5618%、`pygments/lexers/jvm.py` 89.5522%。本轮为编译后复验，直接复用 0007 的覆盖率报告（源码与测试未变化）。
