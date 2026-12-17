# 覆盖率口径 — unit_test attempt 0003

## scope

- 覆盖率测量范围：`pygments/*`
- 依据：项目根 `.coveragerc` 的 `include = pygments/*`
- 测量命令：`PYTHONPATH=".:$test_deps" python3 -m coverage run --source=pygments -m pytest -q tests/test_regexlexer.py`
- 分母：15966 statements（coverage.py 7.17.5 实测）
- 阈值：未指定（plan.json `ci.coverage.threshold` 未指定），报告真实覆盖率，不编造达标

## 结果

- statement coverage：5.56%（888 / 15966）
- line coverage：5.56%
- 变更文件 `pygments/lexers/jvm.py`：89.55%（180 / 201）
- `coverage_passed`：true（无阈值，覆盖率报告成功生成且无门槛违例）
