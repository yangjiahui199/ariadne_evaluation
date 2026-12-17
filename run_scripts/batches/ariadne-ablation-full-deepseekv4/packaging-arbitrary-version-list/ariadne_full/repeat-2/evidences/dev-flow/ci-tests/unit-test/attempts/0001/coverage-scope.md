# 覆盖率口径（unit_test attempt 0001）

- 覆盖范围（scope）：`packaging._parser`，即本次唯一被修改的生产模块 `src/packaging/_parser.py`（269 条语句 / 92 条分支）。修复与回归测试均针对该模块的任意版本边界切分逻辑。
- 口径：coverage.py 7.17.5，`branch = true`。原始 JSON 见 `coverage.json`。
- statement 覆盖率：93.68%（`percent_statements_covered`，252/269 行覆盖，缺失 17 行）。
- branch 覆盖率：86.96%（`percent_branches_covered`，80 条已覆盖 / 92 条分支，10 条部分覆盖）。
- 任务未给定数值覆盖率阈值（plan.json `coverage.threshold = null`），故如实记录真实覆盖率，不编造阈值，也不套用项目全局 `fail_under=100`（该值针对整个 `packaging` 包的整测套件，与本单测口径不同）。
- 未删除失败用例、未降低断言、未缩小统计 scope 以假装达标；新增回归用例均真实执行。
