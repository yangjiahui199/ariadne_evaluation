# 单元测试（完整 CI 轮）：Version 下标与切片支持标准索引协议（__index__）

- plan_id：`semver-index-protocol-multi`
- 阶段：`unit_test`
- attempt：`0007`（完整五阶段 CI 轮，fresh 执行）
- 隔离测试依赖：`/tmp/tmp.EH6HweAEVL`（`pip install --target` 安装 `pytest>=8,<10` + `pytest-cov`，实际 `pytest 9.2.0`、`pytest-cov 7.1.0`、`coverage 7.18.0`，pip 退出码 0）
- 结论：**passed**（退出码 0，176 passed）

## 命令

```text
PYTHONPATH="src:/tmp/tmp.EH6HweAEVL" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py
```

## 退出码与结果

- 退出码：`0`
- 结果：`176 passed in 0.23s`
- 覆盖：`tests/test_index.py`（含直接下标 `__index__`、切片 start/stop `__index__`、负 `__index__` 边界、仅 `__int__`/非索引类型 TypeError、缺失部分 IndexError）+ `tests/test_compare.py`（未改动，作为回归只读）。

## 覆盖率（本轮单独实测，非指定命令携带）

- scope：`src/semver/version.py`
- statement：`60.13%`（190/316），line：`60.13%`，branch：`42.45%`（45/106，`pytest-cov` + `.coveragerc` `branch=True`；term 报告综合 `Cover 55.7%`）
- 无覆盖率阈值（plan.json 未定义阈值），如实报告；`coverage_passed=true` 仅表示不存在未满足的阈值门禁。

## 说明

- 未跳过旧用例、未放松断言、未使用真实外部服务（无网络/数据库/第三方 API）。
- 命令携带 `-o addopts=`（禁用项目 `addopts` 的 `--doctest-*`/`--import-mode` 等覆盖），按计划口径执行。
- 本轮为完整 CI 的一部分；编译/部署/功能测试由后续子阶段执行。
