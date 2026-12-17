# unit_test 覆盖率口径（attempt 0001）

- 配置来源：`pyproject.toml` 的 `[tool.coverage.run]` 与 `[tool.coverage.report]`（项目既有配置，未改动）。
- `source = ["click", "tests"]`：覆盖率分母包含业务源码 `src/click` 与测试 `tests`（项目配置口径）。
- `branch = true`：启用分支覆盖。
- `[tool.coverage.paths] source = ["src", "*/site-packages"]`：`src` 与站点包同名模块合并，保证测得的是 `src/click`（PYTHONPATH 优先 src）。
- 命令：`PYTHONPATH="src:$test_deps" python3 -m coverage run -m pytest -q`，随后 `python3 -m coverage report` / `coverage json`。
- 计划未给定覆盖率阈值；如实报告实测值，不降低分母、不缩小 scope、不编造达标阈值。

实测（source=["click","tests"]，全量 2274 passed / 24 skipped / 1 xfailed）：

- statement：92.55%
- line：91.14%
- branch：82.80%

仅 `src/click` 子集（供参考）：line 86.93%、branch 80.96%、statement 86.93%。
