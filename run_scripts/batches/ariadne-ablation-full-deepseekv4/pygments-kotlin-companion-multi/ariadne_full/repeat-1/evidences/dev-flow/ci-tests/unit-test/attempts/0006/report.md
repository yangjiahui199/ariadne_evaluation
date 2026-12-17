# Unit Test — revision 7 (pygments-kotlin-companion)

- plan_id: `pygments-kotlin-companion`
- revision: 7（turn 9：完整 CI 的 unit_test 子阶段）
- todo_id: T06
- result: **passed**（隔离依赖 + 三命令序列全部退出码 0；14/14 通过 ×2；真实覆盖率已记录）

## 1. 隔离依赖（C4 / AC6）

- 命令：`test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10" "coverage"`
- 实际 `test_deps=/tmp/tmp.ISRozdXT0k`（工作区外 mktemp 隔离目录，未修改项目依赖文件）
- 安装结果：`pytest 9.2.0`（满足 `>=8,<10`）、`coverage 7.18.0`，退出码 **0**
  （install.log 尾行 `Successfully installed coverage-7.18.0 iniconfig-2.3.1 packaging-26.4 pluggy-1.7.0 pygments-2.21.0 pytest-9.2.0`；
  `byted-gmpt-test-cli` 的 packaging 冲突为 pip 解析器警告，与本项目隔离目录无关，不影响测试执行）

## 2. 三命令序列（R11 / AC15 本地命令）

| # | 命令 | 退出码 | 结果 |
| --- | --- | --- | --- |
| 1 | `PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py` | 0 | `14 passed in 0.12s` |
| 2 | `python3 -m compileall -q pygments/lexers/jvm.py` | 0 | 无输出（静默成功） |
| 3 | `PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py` | 0 | `14 passed in 0.12s` |

- 第一次与第二次 pytest 均 `14 passed`（14 收集 = 14 通过，0 失败、0 跳过）。

收集到的 14 个用例（`--collect-only` 确认，含 5 个既有 MyLexer 用例 + 9 个 Kotlin 回归，旧用例
未被删除/跳过/削弱）：

```text
test_tuple / test_multiline / test_default / test_pop_empty_regular / test_pop_empty_tuple
test_kotlin_anonymous_companion_object
test_kotlin_named_companion_object
test_kotlin_named_companion_nested_class
test_kotlin_anonymous_companion_does_not_consume_following_class
test_kotlin_anonymous_companion_multiline_then_class
test_kotlin_object_expression_unchanged
test_kotlin_anonymous_companion_object_no_name
test_kotlin_named_companion_object_named
test_kotlin_anonymous_named_companions_then_following_class
```

## 3. Kotlin fixture golden 核对（R4 / AC4）

- 命令：`PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/snippets/kotlin/test_anonymous_companion_object.txt`
- 退出码：**0**，结果：`1 passed in 0.12s`
- `tests/snippets/kotlin/test_anonymous_companion_object.txt` 的 `---tokens---` golden 与修复后
  lexer 输出一致：匿名 companion `{` 为 Punctuation、命名 companion 名称与普通 class 名为 Name.Class、
  合法嵌套/结束标点不退化、无 `Error`、源文本 token 重组无损。

## 4. 覆盖率（真实测量，未编造）

- 命令：`COVERAGE_FILE=<attempt>/.coverage PYTHONPATH=".:$test_deps" python3 -m coverage run --branch --source=pygments.lexers.jvm -m pytest -q tests/test_regexlexer.py`
  （`COVERAGE_FILE` 指向 artifacts 内，避免污染 review 扫描范围）
- scope：`pygments/lexers/jvm.py`（coverage_scope.txt）
- 结果（coverage.json / coverage.txt）：

| 口径 | 值 |
| --- | --- |
| 语句覆盖率（statement，percent_statements_covered） | 89.55%（180/201） |
| 行覆盖率（line，percent_covered） | 83.72% |
| 分支覆盖率（branch） | 0.0%（0/14） |

- 变更规则 `jvm.py:1186`（`(r'\{', Punctuation, '#pop')`）位于被执行的 `tokens` 字典语句内
  （statement 起始行 jvm.py:1121 已覆盖），且不在缺失行列表（缺失行：151-160, 540-542, 619,
  1743-1752）；匿名/命名 companion 回归测试直接断言该规则行为（`braces[0][0] is Punctuation`
  等），即变更规则被回归测试实际覆盖。
- 覆盖率阈值：plan revision 7 未给定显式阈值；按 stages 契约如实报告，`coverage_passed=true`
  （变更行已覆盖、无缩水/排除应测代码）。

## 5. 结论

隔离依赖 + 三命令序列全部退出码 0（pytest 14/14 通过 ×2、compileall 0）、fixture golden 1 passed、
真实覆盖率已记录，**unit_test 通过**。
