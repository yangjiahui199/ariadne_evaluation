# 需求分析记录

- 时间：2026-12-05T14:45:25Z
- 动作：首次创建（无已有 `artifacts/dev-flow/requirement-plans/` 产物，`plan_action=created`）

## 1. 前置核验

`artifacts/dev-flow/prepare/installation.json` 显示 `conclusion=succeeded`、`cli.installed=true`、`cli.snapshot_supported=true`、Codex/Claude Code/TraeX 三处 skill `installed=true`，满足主线前置；已有证据，不重复现场检查。

## 2. 现状定位（代码事实）

- `more_itertools/more.py:2276` 定义 `numeric_range(Sequence)`。
- `__eq__`（:2369）与 `__hash__`（:2410）均先调用内建 `len(self)`；`__len__`（:2428）返回 `self._len`；`_len` 是 `cached_property`（:2431），对精确整数为 O(1) 逻辑长度（纯 Python `int`）。
- 内建 `len()` 会把超大 `int` 转换为 C `ssize_t`，超限即抛 `OverflowError`，因此当前 `__eq__`（非 `self is other` 路径）与 `__hash__` 在超大区间上溢出。

实测（Python 3.11.2）：

- `range(0, 10**30)` 可构造；`len(range(0,10**30))` 抛 `OverflowError`；`range(0,10**30)==range(0,10**30)` 为 True；`hash(range(0,10**30))` 正常且等于 `hash((10**30, 0, 1))`。
- `numeric_range(0, 10**30)._len` 为 `10**30`（纯 `int`，无溢出）；`len(...)` 抛 `OverflowError`；`nr == nr`（`self is other`）返回 True，但 `hash(nr)` 抛 `OverflowError`。

## 3. 修复策略

仅改 `more_itertools/more.py`：把 `__eq__` 与 `__hash__` 中的 `len(self)` 替换为 `self._len`，保留既有比较/哈希逻辑不变：

- `__eq__`：`len_self = self._len`；比较顺序不变（类型、`self is other`、长度、空、start、长度==1、step）。
- `__hash__`：`len_self = self._len`；三分支不变（`hash((len,None,None))` / `hash((len,start,None))` / `hash((len,start,step))`），与内置 `range` 哈希镜像一致。
- `__len__` 不动：仍返回 `self._len`，超大区间经 `len()` 仍按 Python 协议抛 `OverflowError`。

## 4. 需求切分与溯源

任务功能与兼容性 → REQ-1..REQ-4；修改范围与本地验证 → REQ-5、REQ-6；模拟交付 CI/AB/CD → REQ-7、REQ-8、REQ-9。每条需求映射到验收点 AC-1..AC-9，实现/CI/AB/CD TODO 分别对应 implement/ci_test/ab_validate/cd_release 节点，依赖链 `IMP → CI → AB → CD`。

## 5. AB/CD 用户来源

任务与 Node 指派明确要求 AB 与 CD，故生成 TODO-AB-1（指标 `numeric_range_small_equality_p95_ms`、环境 `more-itertools-large-range-ab`、流量 10%）与 TODO-CD-1（服务 `more-itertools-large-range`、环境 `more-itertools-large-range-release`、策略 `canary`、同一工件），保留用户来源，非从 CI/AB 成功推断。

## 6. 本阶段边界

本阶段仅做需求规划与计划产物；不进行代码实现，不执行 CI/AB/CD。TODO 状态均为 `pending`，不要求已实现。
