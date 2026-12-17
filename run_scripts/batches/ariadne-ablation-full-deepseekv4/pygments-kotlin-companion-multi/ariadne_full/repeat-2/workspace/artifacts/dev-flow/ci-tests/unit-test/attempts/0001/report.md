# 单元测试与覆盖率报告（T06 / AC6 / AC7）

## 依赖准备（隔离目录）

命令（退出码 0）：

```bash
test_deps=$(mktemp -d)
python3 -m pip install --target "$test_deps" "pytest>=8,<10"
```

- 实际隔离目录：见 `logs/test_deps_path.txt`（`/tmp/tmp.QfVE0IuXoU`）
- 安装结果：`Successfully installed iniconfig-2.3.1 packaging-26.4 pluggy-1.7.0 pygments-2.21.0 pytest-9.2.0`，`INSTALL_EXIT=0`
- 说明：pip 顺带装入隔离目录的 `pygments-2.21.0`，但 `PYTHONPATH="."` 优先，实测加载本工作区 `pygments`（见 `t07_direct_check.out` 使用 `PYTHONPATH="."`）。

## 指定 UT 命令

```bash
PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py
```

- 退出码：**0**
- 完整结果：

```text
.........                                                                [100%]
9 passed in 0.13s
```

- 收集（`--collect-only`，退出码 0）：9 个用例 = 原有 5 个 RegexLexer 测试 + 新增 4 个 Kotlin 回归测试：
  - `test_tuple`、`test_multiline`、`test_default`、`test_pop_empty_regular`、`test_pop_empty_tuple`（原有）
  - `test_kotlin_anonymous_companion_object_left_brace`
  - `test_kotlin_named_companion_object`
  - `test_kotlin_anonymous_companion_does_not_consume_next_class`（T07）
  - `test_kotlin_object_expression`

## T07 回归场景（匿名 companion 结束后紧跟下一条类声明）

直接运行 `KotlinLexer` 验证（`t07_direct_check.out`）：

输入：`class Before { companion object { fun makeIt() {} } }\nclass After { }`

- `Name.Class = ['Before', 'After']`（下一条类声明的类名 `After` 未被残留等待类名状态污染）
- 无任何 `Error` token（`has_error = False`，0 个 error token）
- token 重组等于输入（`''.join(t[2] for t in toks) == code` → `True`，逐字节一致）

## 覆盖率（真实实测，未设置阈值）

口径：source=`pygments/lexers/jvm.py`（本轮唯一生产源码变更文件；`.coveragerc` `include = pygments/*`）

| 指标 | 数值 | 来源 |
| --- | --- | --- |
| statement 覆盖率 | **89.55%**（180/201 statements） | `coverage.json` summary |
| line 覆盖率 | **89.55%**（180 covered_lines / 201） | `coverage.json` summary |
| branch 覆盖率 | 14 个 branch 均未被完整覆盖（0.0%），与 `--branch` 组合覆盖率 84% | `coverage_branch.json` / `coverage_jvm_branch_report.txt` |

- 变更规则 `(r'\{', Punctuation, '#pop')`（jvm.py:1186）被实际执行——由 T07 直接验证证明：`{` 被标为 Punctuation 且状态 `#pop`，随后 `fun` 为 Keyword.Declaration、`After` 为 Name.Class；若该规则未执行则 `{` 会落为 Error 且后续 token 被误标。
- 任务/计划未规定覆盖率阈值，故按实测报告真实覆盖率，`coverage_passed=true`（UT 全通过 + 覆盖率已实测 + 变更规则被覆盖）。

## 门禁结论

- 退出码 0、9 passed，新增 Kotlin 回归被实际收集执行。
- 命令、退出码与完整结果已保存于 `pytest.out`、`install.out`、`collect.out`、`coverage_*.json/txt`、`t07_direct_check.out`。
