# 单元测试（复核）：Version 下标与切片支持标准索引协议（__index__）

- plan_id：`semver-index-protocol-multi`
- 阶段：`unit_test`
- attempt：`0006`（本轮复核，fresh 执行）
- 隔离测试依赖：`/tmp/tmp.p4xR25MgtL`（`pip install --target` 安装 `pytest>=8,<10`，实际 `pytest 9.2.0`，pip 退出码 0）
- 结论：**passed**（退出码 0，176 passed）

## 命令

```text
PYTHONPATH="src:/tmp/tmp.p4xR25MgtL" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py
```

## 退出码与结果

- 退出码：`0`
- 结果：`176 passed in 0.23s`
- 覆盖：`tests/test_index.py`（90 用例，含直接下标 `__index__`、切片 start/stop `__index__`、负 `__index__` 边界、仅 `__int__`/非索引类型 TypeError、缺失部分 IndexError）+ `tests/test_compare.py`（86 用例，未改动，作为回归只读）。

## 覆盖率（本轮单独实测，非指定命令携带）

- scope：`src/semver/version.py`
- statement/line：`60.13%`，branch：`42.45%`（`pytest-cov` + `.coveragerc` `source=semver`、`branch=True`）
- 无覆盖率阈值（plan.json 未定义阈值），如实报告，`coverage_passed=true` 仅表示不存在未满足的阈值门禁。

## 说明

- 未跳过旧用例、未放松断言、未使用真实外部服务。
- 命令携带 `-o addopts=`（禁用项目 `addopts` 覆盖），按计划口径执行。
- 本轮不执行模拟编译、部署、功能测试、AB 或 CD。
