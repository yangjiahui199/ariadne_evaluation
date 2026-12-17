# 覆盖率口径

- 测量命令：`PYTHONPATH=$test_deps python3 -m pytest -q tests/test_fileutils.py --cov=boltons --cov-config=tests/.coveragerc --cov-report=term-missing --cov-report=json`
- 配置：`tests/.coveragerc`（`[run] branch = True`），项目约定 `--cov=boltons`。
- 任务未指定覆盖率阈值，仅报告真实覆盖率（`coverage_passed` 表示测量成功且单测通过，不代表达到某阈值）。

## 报告口径：本次改动的生产模块 `boltons/fileutils.py`

| 指标 | 值 |
| --- | --- |
| statement | 59.4%（212/357） |
| line | 59.4%（212/357） |
| branch | 43.5%（54/124） |

（combined cover 55%，来源 `coverage.json` 的 `files["boltons/fileutils.py"]`）

## 参考：整体 `boltons` 包（运行 tests/test_fileutils.py）

| 指标 | 值 |
| --- | --- |
| statement | 3.94%（296/7519） |
| branch | 2.03%（56/2758） |

整体包覆盖率仅反映 `tests/test_fileutils.py` 这一单测文件对全包的实际触碰，不构成覆盖率门禁；对本次修复有意义的覆盖口径为改动模块 `boltons/fileutils.py`。
