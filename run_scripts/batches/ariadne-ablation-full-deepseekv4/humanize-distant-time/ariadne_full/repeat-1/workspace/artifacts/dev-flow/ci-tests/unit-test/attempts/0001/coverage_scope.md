# unit_test 覆盖率口径（attempts/0001）

## 测量命令

```bash
test_deps=/tmp/humanize-test-deps.8F0Vyj
PYTHONPATH="src:$test_deps" python3 -m coverage run --source=humanize --branch -m pytest -q tests/test_time.py
PYTHONPATH="src:$test_deps" python3 -m coverage report --show-missing
```

- 覆盖率工具：coverage.py 7.17.5（系统环境），`--branch` 开启分支统计。
- 源目录：`src/humanize`（`--source=humanize`，PYTHONPATH=src 使 humanize 解析到当前候选 `src/humanize`）。
- 阈值：无（plan.coverage_threshold=null）。本阶段如实报告，不设定/降低阈值。

## 口径（本 UT 范围）

UT 命令为 `pytest -q tests/test_time.py`，被测业务模块为 `src/humanize/time.py`。其单文件真实覆盖率：

| 指标 | 数值 |
| --- | --- |
| statements | 286 / 286（0 missing）→ 100.0% |
| line | 99.04% |
| branch | 126 / 130 → 96.92%（4 个部分覆盖均为既有等价分支） |

statement 100%、line 99.04%、branch 96.92% 三者口径互不替代，均来自 `coverage.json` 原始报告。

## 参考（非本 UT 范围）

整个 `humanize` 包总计 64%（filesize/i18n/lists/number 由其他测试文件覆盖）。仅作参考，不纳入 unit_test 阶段的达标判断。
