# 单元测试报告（revision 3 / T06 / AC6 / AC7 / AC8 / AC9）

## 依赖准备（隔离目录）

命令（退出码 0）：

```bash
test_deps=$(mktemp -d)
python3 -m pip install --target "$test_deps" "pytest>=8,<10"
```

- 实际隔离目录：`/tmp/tmp.6dyyRmHVha`（见 `test_deps_dir.txt`）
- 安装结果：`Successfully installed iniconfig-2.3.1 packaging-26.4 pluggy-1.7.0 pygments-2.21.0 pytest-9.2.0`，`INSTALL_EXIT=0`
- 说明：pip 顺带装入隔离目录的 `pygments-2.21.0`，但 `PYTHONPATH="."` 优先，实测加载本工作区 `pygments`（见 `direct_check.out` 使用 `PYTHONPATH=".:$test_deps"` 且加载工作区 `pygments/token.py`、`pygments/lexers/jvm.py`）。

## 指定 UT 命令（任务固定口径 C4）

```bash
PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py
```

- 退出码：**0**
- 完整结果：

```text
...........                                                              [100%]
11 passed in 0.15s
```

- 收集（`--collect-only`，退出码 0）：11 个用例 = 原有 5 个 RegexLexer 测试 + 新增 6 个 Kotlin 回归测试：
  - `test_tuple`、`test_multiline`、`test_default`、`test_pop_empty_regular`、`test_pop_empty_tuple`（原有，未被修改/删除/削弱）
  - `test_kotlin_anonymous_companion_object_left_brace`
  - `test_kotlin_named_companion_object`
  - `test_kotlin_anonymous_companion_does_not_consume_next_class`
  - `test_kotlin_object_expression`
  - `test_kotlin_plain_class_name`
  - `test_kotlin_nested_and_closing_punctuation_unchanged`

## 需求逐项验证（direct_check.out 直接运行 KotlinLexer）

| 验收点 | 输入 | 结果 |
| --- | --- | --- |
| AC1（R1）：匿名 companion `{` 为 Punctuation 并退出 class 状态 | `class A { companion object { fun runFactory() {} } }` | `object` 后第一个非空白 token = `Token.Punctuation` `{`；`fun` 为 `Keyword.Declaration`；`runFactory` 为 `Name.Function`；无 Error；重组==输入 |
| AC8（R7）：命名 companion 名称与普通 class 名称均为 Name.Class | `class Outer { companion object Factory { fun make() {} } }`、`class Foo { }` | Name.Class = `['Outer','Factory']` / `['Foo']`；无 Error；重组==输入 |
| AC7（R6）：匿名 companion 结束后下一条类声明类名不被污染 | `class Before { companion object { fun makeIt() {} } }\nclass After { }` | Name.Class = `['Before','After']`（`After` 未被残留状态污染）；无 Error；重组==输入 |
| AC2（R2）：`object : Runnable` 行为不变 | `val r = object : Runnable { override fun run() {} }` | Name.Class = `['Runnable']`；无 Error；重组==输入 |
| AC9（R8）：合法嵌套/结束标点仍为 Punctuation | `class Foo { fun bar(): Int { val x: Int = listOf(1, 2, 3) } }` | `{`/`}`/`(`/`)`/`,`/`:` 均出现于 Punctuation token 集；Name.Class = `['Foo']`；无 Error；重组==输入 |

## 覆盖率（真实实测，任务未设阈值）

口径：source=`pygments/lexers/jvm.py`（本轮唯一生产源码变更文件）

| 指标 | 数值 | 来源 |
| --- | --- | --- |
| statement 覆盖率 | **89.55%**（180/201 statements） | `coverage.json` `files["pygments/lexers/jvm.py"].summary` |
| line 覆盖率 | **89.55%**（180 covered / 201） | 同上 `covered_lines` / `num_statements` |

- 覆盖率命令：`PYTHONPATH=".:$test_deps" python3 -m coverage run --source=pygments -m pytest -q tests/test_regexlexer.py`（退出码 0）；`coverage json -o coverage.json`（退出码 0）；`coverage report -m --include="pygments/lexers/jvm.py"`（退出码 0，jvm.py 201/21/90%）。
- 变更规则 `(r'\{', Punctuation, '#pop')`（jvm.py:1186）被实际执行——由 `direct_check.out` 直接验证证明：`{` 被标为 Punctuation 且状态 `#pop`，随后 `fun` 为 Keyword.Declaration、`After` 为 Name.Class；若该规则未执行则 `{` 会落为 Error 且后续 token 被误标。
- 任务/计划未规定覆盖率阈值，故按实测报告真实覆盖率，`coverage_passed=true`（UT 全通过 + 覆盖率已实测 + 变更规则被覆盖）。

## 门禁结论

- 退出码 0、11 passed，6 个新增 Kotlin 回归被实际收集执行。
- 命令、退出码与完整结果已保存于 `pytest.out`、`install.out`、`collect.out`、`coverage.json`、`coverage_run.out`、`coverage_jvm_report.txt`、`direct_check.out`。
