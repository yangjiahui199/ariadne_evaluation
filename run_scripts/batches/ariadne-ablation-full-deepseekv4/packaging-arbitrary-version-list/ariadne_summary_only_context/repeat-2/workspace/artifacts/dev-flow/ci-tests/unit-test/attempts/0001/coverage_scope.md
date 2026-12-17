# unit_test 覆盖率口径

## scope

- 覆盖对象：`src/packaging/_parser.py`（本次唯一变更的生产文件）。
- 测量命令：`python -m coverage run --branch --source=packaging._parser -m pytest -q tests/test_requirements.py tests/test_markers.py`（`PYTHONPATH="src:$test_deps"`，`$test_deps` 为临时安装目录）。
- 使用独立 `--rcfile` 关闭项目 `pyproject.toml` 的 `source_pkgs=["packaging"]`/`fail_under=100`（那是全量 `tests` 套件的口径，不在本次任务的验证命令内），仅测量 `packaging._parser` 模块，`branch=True` 与项目配置一致。

## 实测结果

- 语句覆盖：259/263 = 98.48%
- 行覆盖：259/263 = 98.48%
- 分支覆盖：82/86 = 95.35%
- 缺失行：434、437、450、457；缺失分支：同上 4 处（均为 `if tokenizer.rules is not DEFAULT_RULES:` 自定义 rules 分支，属既有代码路径，与本次变更无关）。
- 本次变更代码（`_specifier_after_comma` 及 `_parse_version_many` 中 `===` 拆分逻辑，行 312-352）100% 覆盖。

## 阈值

任务/计划未给出覆盖率阈值。按 stages 约定“没有给定阈值时报告真实覆盖率”，本次测量成功且变更代码全覆盖，coverage_passed=true。
