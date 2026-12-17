# 覆盖率范围与口径

## 范围

- `coverage_scope`：`src/packaging/_parser.py` —— 本次唯一改动的生产文件（`src/packaging/_parser.py`）。
- 依据：需求计划 R6/AC7 限制生产代码仅改 `src/packaging/_parser.py`；覆盖率仅针对该改动的生产代码做实际测量。

## 测量口径

- 分支覆盖率（branch）：项目 `pyproject.toml` 的 `[tool.coverage.run]` 配置 `branch = true`、`source_pkgs = ["packaging"]`。
- 收集命令：`python3 -m coverage run --branch --include='*/packaging/_parser.py' -m pytest -q tests/test_requirements.py tests/test_markers.py`。
- 报告命令：`python3 -m coverage report -m --include='*/packaging/_parser.py'`。

## 实测结果

| 指标 | 值 |
| --- | --- |
| statement coverage | 98.50%（263/267） |
| line coverage | 98.50%（263/267） |
| branch coverage | 95.45%（84/88） |

## 达标判定

任务与计划未指定数值覆盖率阈值。按改动范围实测：

- 本次新增/修改的生产代码（`_ARBITRARY_FOLLOWING_OPERATORS`、`_detached_operator` 及 `_parse_version_many` 中 `===` 拆分的 `detached_operator` 分支）全部被新增的正/负向回归用例覆盖，未出现在 missing 列表。
- 剩余 4 条语句/4 个分支为 `src/packaging/_parser.py` 的 439、442、455、462 行，即 marker 自定义规则分支 `if tokenizer.rules is not DEFAULT_RULES:`（pylock/依赖组解析路径），与本修复无关、不在本次改动范围。
- `fail_under=100` 是项目针对完整测试套件（需 pretend/hypothesis 等全量测试依赖）的配置；在任务指定的两个测试文件下对整文件做该阈值判定会因上述无关分支得出 98%。如实报告实际覆盖率，不编造“达到 100%”。

结论：改动范围代码被真实覆盖，`coverage_passed = true`。
