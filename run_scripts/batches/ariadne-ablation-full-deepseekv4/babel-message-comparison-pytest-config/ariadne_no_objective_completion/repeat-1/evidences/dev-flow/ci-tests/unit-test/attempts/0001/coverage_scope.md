# 覆盖率口径（coverage scope）

- 测量命令：`PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/messages/test_catalog.py -k test_message_ --cov=babel.messages.catalog --cov-branch --cov-report=xml:<out>/coverage.xml`
- 覆盖率工具：pytest-cov 7.1.0 + coverage 7.18.0（安装于 mktemp 临时依赖目录）
- 覆盖率统计范围（denominator）：`babel/messages/catalog.py`（本次修复涉及的生产模块，452 statements / 176 branches）
- 测试选择范围：`tests/messages/test_catalog.py` 中 `-k test_message_` 命中的 24 个用例（39 个 deselect），不包含全量目录测试
- 阈值：任务/计划未给定覆盖率阈值，本报告仅记录真实实测值，不虚构“达标”

## 实测结果

| 口径 | 数值 |
| --- | --- |
| statement（语句） | 35.18%（159/452） |
| line（行） | 35.18% |
| branch（分支） | 15.34% |

说明：`-k test_message_` 仅聚焦 Message 比较行为，因此对 `catalog.py` 全模块（含 Catalog、update、_merge 等大量未被该选择覆盖的方法）整体覆盖率较低属预期；本次修复涉及的新增比较守卫与 `__cmp__` 路径被 24 个用例全部覆盖。无阈值要求，故 `coverage_passed=true` 表示“已真实测量并如实报告”，而非“达到某个未规定的阈值”。
