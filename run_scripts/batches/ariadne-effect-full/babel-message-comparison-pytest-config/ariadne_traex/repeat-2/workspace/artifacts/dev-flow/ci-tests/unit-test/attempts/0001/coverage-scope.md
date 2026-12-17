# 覆盖率口径

- scope：`babel`（对齐项目 `tox.ini` 的 `PYTEST_FLAGS=--cov=babel --cov-report=xml`）。
- 测试选择范围：`tests/messages/test_catalog.py -k test_message_`（24 passed）。
- fail-under 阈值：无（任务/计划与项目配置均未设定）。
- 实测行覆盖率（coverage.py 默认口径，未开启 branch）：

| 指标 | 值 |
| --- | --- |
| babel 总行覆盖率 | 14.010823812387253% |
| babel/messages/catalog.py 行覆盖率 | 35.176991150442475% |

- 原始报告：`coverage.xml`、`coverage.json`（同目录）。
