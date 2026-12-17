# unit_test 覆盖率口径（scope 说明）

## 测量范围（coverage scope）

- 被测源码根：`boltons`（整个业务源码包，与 scope.json 的 source 路径一致）。
- 触发的测试：`tests/test_fileutils.py`（本任务要求的单测文件）。
- 分支测量：启用（`--cov-config=tests/.coveragerc`，其中 `branch = True`）。

## 阈值

本任务/计划（`artifacts/dev-flow/requirement-plans/plan.json` 的 `build_test_info`）未规定覆盖率阈值。此处报告真实测量值，不把覆盖率作为独立通过门禁；`coverage_passed=true` 表示覆盖率测量成功完成且不存在未满足的配置阈值。

## 实测结果（boltons 全包，触发 tests/test_fileutils.py）

- 语句/行数：7519 行，覆盖 296 行。
- 分支：2758 个，完全覆盖 56 个，部分覆盖 18 个。
- 行覆盖率：3.94%（296 / 7519）。
- 分支覆盖率：2.03%（56 / 2758）。
- coverage.py 综合 percent_covered：3.43%。

> 注：单测文件只覆盖 `boltons/fileutils.py` 的 rotate_file 相关路径（fileutils.py 行覆盖约 59.4%），其余模块因未被 `tests/test_fileutils.py` 触发而显示为未覆盖，属正常口径。

## 命令

```
PYTHONPATH="$test_deps" python3 -m pytest -q tests/test_fileutils.py \
  --cov=boltons --cov-config=tests/.coveragerc \
  --cov-report=term-missing --cov-report=json:<coverage.json>
```

退出码 0。原始报告：`coverage.json`（机器可读）与 `coverage_term.log`（term-missing）。
