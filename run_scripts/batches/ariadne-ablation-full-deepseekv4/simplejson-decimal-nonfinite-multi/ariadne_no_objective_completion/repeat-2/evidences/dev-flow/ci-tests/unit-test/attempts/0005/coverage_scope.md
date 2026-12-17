# UT 覆盖率口径（attempt 0005）

## 测量命令

```bash
python3 -m coverage run --branch --source=simplejson -m simplejson.tests._cibw_runner .
python3 -m coverage report -m simplejson/encoder.py simplejson/tests/test_decimal.py
python3 -m coverage json -o coverage.json   # 全量 totals
```

## 口径与分母

- 运行范围：`_cibw_runner` 双路径（C 加速 + `NoExtensionTestSuite` 纯 Python），`--source=simplejson` 覆盖整个 simplejson 包。
- 变更文件口径：`simplejson/encoder.py` 与 `simplejson/tests/test_decimal.py` 两个 Python 源文件。
- `simplejson/_speedups.c` 为 C 扩展，coverage.py 无法插桩；其覆盖由默认 C 路径 `python3 -m unittest discover -s simplejson/tests`、wiring 检查（`c_make_encoder is make_encoder`）以及 `decimal_dual.txt`（C vs 纯 Python 50 项 0 mismatch）证明。

## 实测结果

### 变更文件（encoder.py + test_decimal.py）

| 文件 | Stmts | Miss | Branch | BrPart | Cover |
| --- | --- | --- | --- | --- | --- |
| simplejson/encoder.py | 446 | 23 | 290 | 14 | 93% |
| simplejson/tests/test_decimal.py | 96 | 0 | 28 | 0 | 100% |
| TOTAL | 542 | 23 | 318 | 14 | 94% |

`test_decimal.py` 100% 覆盖（13 用例全部执行，7 个新增回归无 skip）。

### 全量 simplejson（--source=simplejson）

- statement_coverage_percent: 86.36（percent_statements_covered = 86.35578583765113）
- line_coverage_percent: 86.03（percent_covered = 86.0324443222436）
- branch_coverage_percent: 84.77（percent_branches_covered = 84.77088948787062）
- TOTAL: 2895 statements, 395 miss

## 阈值

当前有效需求计划未给定覆盖率阈值（见 `artifacts/dev-flow/requirement-plans/plan.json` constraints/todos），故仅报告真实覆盖率，不声称达到某一固定目标。

## 与 attempts/0003 一致性

本轮（0005）重新构建 C 扩展（`REQUIRE_SPEEDUPS=1 python3 setup.py build_ext --inplace`）后重跑，全量 totals 与 attempts/0003 完全一致（statement 86.36 / line 86.03 / branch 84.77，2895 statements / 395 miss），证明功能源码自 0003 以来未变化、覆盖率稳定。
