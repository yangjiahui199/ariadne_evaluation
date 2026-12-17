# unit_test 覆盖率口径

- 覆盖率工具：系统 `coverage` 模块（7.17.5，非 pytest-cov）。
- 测量命令：`PYTHONPATH="src:$test_deps" COVERAGE_FILE=<attempt>/.coverage python3 -m coverage run --source=src/tablib -m pytest -o addopts= -q tests/test_tablib.py -k stack`
- 测量范围（scope）：`src/tablib`（被测业务源码，与项目 pytest.ini 的 `--cov=tablib` 对应）。
- 口径：line coverage（`coverage report` 的 Cover 列），TOTAL 2025 stmts / 1710 missed → 16%。
- 阈值：任务/计划未给定覆盖率阈值，报告真实覆盖率，不编造达标结论。
- 说明：`-k stack` 仅运行 stack 相关用例，故全源码包覆盖率较低（core.py 46%）；该数字为本次 UT 选择的真实测量值。
