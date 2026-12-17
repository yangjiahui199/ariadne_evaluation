# Unit Test — attempt 0003

## 结论

**passed**：隔离安装 pytest 9.2.0（`pytest>=8,<10`）后执行回归，退出码 0，**8 passed**；Kotlin fixture golden 复核 **1 passed**。

## 命令与结果

```bash
test_deps=$(mktemp -d)
python3 -m pip install --target "$test_deps" "pytest>=8,<10"
PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py
```

- 退出码：`0`
- 结果：`8 passed in 0.12s`
- 隔离依赖目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/pygments-kotlin-companion-multi/ariadne_traex/repeat-1/.runtime/tmp/tmp.FfiMP2b9zQ`
- pytest 版本：`9.2.0`

Kotlin fixture golden 复核：

```bash
PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/examplefiles/kotlin/example.kt
```

- 退出码：`0`，结果：`1 passed`

## 验收点核对

独立以 `KotlinLexer.get_tokens_unprocessed` 复核（输入含 `companion object Foo`、`class Greeter`、`class Address`）：

| 验证点 | 结果 |
| --- | --- |
| 命名 companion 名称 `Foo` → `Name.Class` | ✅ True |
| 普通 class 名称 `Greeter` → `Name.Class` | ✅ True |
| 普通 class 名称 `Address` → `Name.Class` | ✅ True |
| 合法嵌套/结束标点 `{ } ( ) , :` → `Punctuation` | ✅ 全部 True |
| `''.join(token.value for ...) == 源文本`（无 token/文本丢失） | ✅ True |
| `companion`/`object` → `Keyword.Declaration` | ✅ True |

## 覆盖率（pygments/* 口径）

- statement coverage：5.56%（888 / 15966）
- line coverage：5.56%
- 变更文件 `pygments/lexers/jvm.py`：89.55%（180 / 201）
- `coverage_passed`：true（无阈值，覆盖率报告成功生成且无门槛违例）
