# Unit Test — attempt 0005

## 结论

**passed**：以隔离依赖（pytest 9.2.0，满足 `pytest>=8,<10`）运行 `PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py`，退出码 **0**，结果 **8 passed**；三个 Kotlin 回归（匿名 companion、命名 companion、后续声明）均被收集并执行，无 skip/xfail、无断言放松、无真实外部服务。

## 命令与结果

```bash
PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py
```

- 退出码：`0`
- 结果：`8 passed in 0.13s`
- 隔离依赖目录（`$test_deps`）：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/pygments-kotlin-companion-multi/ariadne_traex/repeat-1/.runtime/tmp/tmp.fHGMXe4VSa`
- pytest 版本：`9.2.0`（`pytest>=8,<10`，已通过 `pip install --target "$test_deps"` 安装）
- 注入方式：`PYTHONPATH=".:$test_deps"`，`.`（工作区根）优先，确保实际执行工作区内的 `pygments/lexers/jvm.py` 与 `tests/test_regexlexer.py`

## 回归收集与执行核对

`pytest -v -rA` 实测收集 8 项，8 项全部 PASSED，无 SKIPPED / XFAILED：

```
tests/test_regexlexer.py::test_kotlin_anonymous_companion PASSED                  [ 75%]
tests/test_regexlexer.py::test_kotlin_next_class_after_anonymous_companion PASSED [ 87%]
tests/test_regexlexer.py::test_kotlin_named_companion_and_class_names PASSED      [100%]
```

| 回归 | 断言 | 结果 |
| --- | --- | --- |
| `test_kotlin_anonymous_companion` | `{` → `Punctuation`，且不期待类名（`val` → `Keyword.Declaration`，未被误分类为 `Name.Class`） | PASSED |
| `test_kotlin_named_companion_and_class_names` | 名称 `Greeter`/`Foo`/`Address` → `Name.Class`；`{ } ( ) , :` → `Punctuation`；`''.join(token.value) == 源文本` | PASSED |
| `test_kotlin_next_class_after_anonymous_companion` | 下一条声明 `class` → `Keyword.Declaration`、`Address` → `Name.Class` 不被污染；`''.join(token.value) == 源文本` | PASSED |

## 断言与外部服务核对

- 断言均为精确 `is` 类型断言与 token 拼接完整源文本断言，无放宽、无删除旧用例。
- 无 `@pytest.mark.skip` / `xfail`；测试全程本地执行，未访问真实外部服务（codspeed 插件显式 disabled，benchmark/cov 为本地插件）。

## 覆盖率

本任务要求的测试命令不含覆盖率口径；`plan.json` 的 `build_test_overview.test_command` 亦未要求覆盖率。未编造覆盖率门禁结论。
