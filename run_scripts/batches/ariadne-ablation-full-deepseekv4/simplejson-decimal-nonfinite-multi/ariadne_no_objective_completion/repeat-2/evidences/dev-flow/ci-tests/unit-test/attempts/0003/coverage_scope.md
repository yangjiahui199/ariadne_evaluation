# UT 覆盖率口径（attempt 0003）

## 测量命令

```bash
python3 -m coverage run --branch --source=simplejson -m simplejson.tests._cibw_runner .
python3 -m coverage report -m simplejson/encoder.py simplejson/tests/test_decimal.py
python3 -m coverage json -o coverage.json   # 全量 totals
```

## 口径与分母

- 运行范围：`_cibw_runner` 双路径（C 加速 + `NoExtensionTestSuite` 纯 Python），`--source=simplejson` 覆盖整个 simplejson 包。
- 变更文件口径：`simplejson/encoder.py` 与 `simplejson/tests/test_decimal.py` 两个 Python 源文件。
- `simplejson/_speedups.c` 为 C 扩展，coverage.py 无法插桩；其覆盖由 `python3 -m unittest discover -s simplejson/tests` 默认 C 路径、wiring 检查（`c_make_encoder is make_encoder`）以及 `verify_matrix.txt`（C vs 纯 Python 双编码器 86 项 0 mismatch）证明。

## 实测结果

### 变更文件（encoder.py + test_decimal.py）

| 文件 | Stmts | Miss | Branch | BrPart | Cover |
| --- | --- | --- | --- | --- | --- |
| simplejson/encoder.py | 446 | 23 | 290 | 14 | 93% |
| simplejson/tests/test_decimal.py | 96 | 0 | 28 | 0 | 100% |
| TOTAL | 542 | 23 | 318 | 14 | 94% |

`test_decimal.py` 100% 覆盖（新增 7 用例全部执行，无 skip）。

### 全量 simplejson（--source=simplejson）

- statement_coverage_percent: 86.36
- line_coverage_percent: 86.03
- branch_coverage_percent: 84.77
- TOTAL: 2895 statements, 395 miss

## 阈值

当前有效需求计划未给定覆盖率阈值（见 `artifacts/dev-flow/requirement-plans/plan.json` constraints/todos），故仅报告真实覆盖率，不声称达到某一固定目标。
