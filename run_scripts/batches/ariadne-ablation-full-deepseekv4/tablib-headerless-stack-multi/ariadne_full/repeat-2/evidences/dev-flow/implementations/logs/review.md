# implement 范围与差异自检（本地 review 口径，非 ci_test 门禁）

- 时间：2026-12-06T10:50:44Z
- 命令：`git diff -- src/tablib/core.py tests/test_tablib.py`（只读核对）+ review 快照对比基线
- 结论：改动仅限允许范围

## 差异核对

- 仅两项文件变化：src/tablib/core.py、tests/test_tablib.py。
- core.py 仅改动 stack_cols 方法体与其 docstring，未触及其他方法。
- test_tablib.py 仅新增/更新 stack_cols 相关用例（无表头拼接 + 有表头及非法混合回归），未改动无关测试。
- 未触及 pyproject.toml、pytest.ini、tox.ini、tests/requirements.txt、docs/** 及 src/tablib/formats/**。

## 快照核对

- 原始 review 基线（worktree/baseline.json）：944f14b435fd2af37dbc81978fdf27f99a6c5b1cc3d88e2d3734875d8b5fd8e3（77 项）。
- 当前 review 快照：6cd6fe0614ab1e69256aeaa109fda5e45a8156884b0054e4ea7e161637dc7900（77 项）。
- 差异集：changed=[src/tablib/core.py, tests/test_tablib.py]，added=[]，removed=[]。
- 生成物 __pycache__ 与 .pytest_cache（历史诊断产生）已清理，未纳入 review 范围。

## 结论

scope_valid：passed。按本次 task 要求不执行本地 review 与 pytest；完整规则 review 与 pytest 由 ci_test 阶段执行。
