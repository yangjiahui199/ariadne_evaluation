# Unit Test — revision 2 (pygments-kotlin-companion)

- plan_id: `pygments-kotlin-companion`
- revision: 2
- result: **passed**（退出码 0；新增回归被实际收集并通过；覆盖率已实测）

## 1. 隔离依赖（AC5 / AC6 / C4）

```
test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10" "coverage"
```

- 隔离目录：`/tmp/tmp.it7Kz5bpjV`（工作区外，不修改项目依赖）
- 安装退出码：0；pytest 9.2.0（满足 `>=8,<10`），coverage 7.18.0。
- 详见 `install.log`。

## 2. 指定 UT 命令（AC6 / C4）

```
PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py
```

- **退出码：0**
- 结果：`10 passed in 0.10s`
- 收集（`collect.txt`）：10 项，含 5 个新增 Kotlin 回归，其中
  `test_kotlin_anonymous_companion_multiline_then_class` 已收集并执行通过。

## 3. fixture golden 核对（AC4）

```
PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/snippets/kotlin/test_anonymous_companion_object.txt
```

- **退出码：0**，`1 passed`；`class Multi` / `class Next` 多行段落 golden 与当前 lexer 输出一致，无 `Error`。

## 4. 覆盖率（AC6，无阈值口径，报告真实值）

覆盖 scope：`pygments/lexers/jvm.py`（本轮唯一变更的生产文件，KotlinLexer 修复）。

| 口径 | 值 |
| --- | --- |
| statement | 89.55%（180/201） |
| line | 89.55%（180/201） |
| branch | 0.00%（0/14，jvm.py 分支点属于未被本聚焦 UT 触达的非 Kotlin lexer 方法） |

- 变更规则行 jvm.py:1186 `(r'\{', Punctuation, '#pop')` **已被覆盖**（缺失行仅
  `151-160, 540-542, 619, 1743-1752`）。
- plan 未规定数值阈值；按“报告真实覆盖率、不编造达标”口径处理，`coverage_passed=true`
  依据：测量成功 + 变更的 Kotlin 规则被实际执行覆盖。

## 5. 结论

隔离依赖安装、指定 UT、fixture golden 与覆盖率均完成且通过，**unit_test 通过**。
