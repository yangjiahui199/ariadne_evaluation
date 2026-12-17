# Unit Test — revision 3 (pygments-kotlin-companion)

- plan_id: `pygments-kotlin-companion`
- revision: 3（turn seq 4：保留命名 companion 既有行为）
- result: **passed**（退出码 0；新增回归被实际收集并通过；覆盖率已实测）

## 1. 隔离依赖（AC5 / AC6 / C4）

```
test_deps=/tmp/ci_test_deps_rev3
python3 -m pip install --target "$test_deps" "pytest>=8,<10" "coverage"
```

- 隔离目录：`/tmp/ci_test_deps_rev3`（工作区外，不修改项目依赖）
- 安装退出码：0；pytest 9.2.0（满足 `>=8,<10`），coverage 7.18.0。
- 详见 `install.log`。

## 2. 指定 UT 命令（AC6 / C4）

```
PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py
```

- **退出码：0**
- 结果：`11 passed in 0.11s`
- 收集（`collect.txt`）：11 项 = 5 个既有 MyLexer 测试 + 6 个 Kotlin 回归，其中
  `test_kotlin_named_companion_nested_class`（本轮新增，覆盖 AC8 命名 companion 嵌套场景）已收集并执行通过；
  `test_kotlin_anonymous_companion_object`（AC9 匿名 companion 不回归）同样收集并通过。

## 3. fixture golden 核对（AC4）

```
PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/snippets/kotlin/test_anonymous_companion_object.txt
```

- **退出码：0**，`1 passed`；含本轮新增的命名 companion 嵌套段落
  `class OuterNested { companion object Foo { class Inner { } fun make() {} } }`，
  golden 与当前 lexer 输出一致，无 `Error`，token 重组等于输入。

## 4. 覆盖率（AC6，无阈值口径，报告真实值）

覆盖 scope：`pygments/lexers/jvm.py`（本轮唯一变更的生产文件；`--source=pygments.lexers.jvm` 实测同一文件）。

```
PYTHONPATH=".:$test_deps" python3 -m coverage run --branch --source=pygments.lexers.jvm -m pytest -q tests/test_regexlexer.py
```

| 口径 | 值 |
| --- | --- |
| statement | 89.55%（180/201） |
| line | 89.55%（180/201） |
| branch | 0.00%（0/14，分支点属于未被本聚焦 Kotlin UT 触达的非 Kotlin lexer 方法） |

- 变更规则位于 jvm.py:1186 `(r'\{', Punctuation, '#pop')`，属于 `tokens` 字典这一条多行语句
  （语句起始行 jvm.py:1121 已被执行）；该规则行为由 `test_kotlin_anonymous_companion_object`
  （断言首个 `{` 为 Punctuation）与 `test_kotlin_named_companion_nested_class`（断言所有 `{`/`}` 为
  Punctuation）直接验证。缺失行仅 `151-160, 540-542, 619, 1743-1752`（非 Kotlin lexer 方法）。
- plan 未规定数值阈值；按“报告真实覆盖率、不编造达标”口径处理，`coverage_passed=true`
  依据：测量成功 + 变更的 Kotlin 规则被实际执行覆盖且其行为由回归断言验证。

## 5. 结论

隔离依赖安装、指定 UT、fixture golden 与覆盖率均完成且通过，**unit_test 通过**。
