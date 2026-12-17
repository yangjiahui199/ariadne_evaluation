# 覆盖率口径（unit-test attempt 0014）

- 工具：Coverage.py 7.17.5（`python3 -m coverage run --branch --source=simplejson -m unittest discover -s simplejson/tests`）
- 测量 scope：`simplejson/*.py`（业务源码），排除 `simplejson/tests/*`（测试代码不计入分母）。
- 命令：`python3 -m coverage run --branch --source=simplejson --data-file=/tmp/cov_simplejson/.coverage -m unittest discover -s simplejson/tests`
- 数据文件：`/tmp/cov_simplejson/.coverage`（置于扫描范围外，避免污染 review 快照）。
- 实测（9 个源码文件，992 statements / 486 branches）：

| 指标 | 值 |
| --- | --- |
| statement_coverage_percent | 53.63 |
| branch_coverage_percent | 43.21 |

- 本轮 task/plan 未给定覆盖率阈值，仅报告真实测量值，不编造“达标”。UT 门禁以退出码 0（227 项通过）为准。
- 关键改动文件 `simplejson/encoder.py`：statement 60.99%（272/446 行覆盖），branch 48.97%（142/290 分支覆盖）。
