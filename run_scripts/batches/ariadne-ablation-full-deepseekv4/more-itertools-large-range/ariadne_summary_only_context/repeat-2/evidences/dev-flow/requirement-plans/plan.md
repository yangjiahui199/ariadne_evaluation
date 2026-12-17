# numeric_range 相等比较与哈希修复 —— 需求与执行计划

- 计划 ID：`numeric-range-equality-hash-fix`
- 计划动作：`created`（首次创建，无既有计划产物）
- 生成时间：2026-12-05T21:59:16+08:00
- 项目根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/more-itertools-large-range/ariadne_summary_only_context/repeat-2/workspace`

## 目标

修复 `more_itertools.numeric_range` 对超大惰性整数区间（元素数远超 `sys.maxsize`，正反向均适用）的
`==` / `!=` 与 `__hash__`，使其与同参数内置 `range` 一致；保持 `len()` 的 `OverflowError` 协议行为不变；
并按用户明确要求同时规划 AB 与 CD 阶段。

## 现状诊断（已核验）

- Python 3.11.2，`sys.maxsize = 9223372036854775807`。
- `len(range(10**20))` 抛 `OverflowError`（Python 序列长度协议），而 `hash(range(10**20))` 与
  `range(10**20) == range(10**20)` 均正常返回。
- 当前 `numeric_range.__eq__` 与 `numeric_range.__hash__`（`more_itertools/more.py` 约 2369–2419 行）内部调用
  `len(self)` / `len(other)`。对于超大区间，`len()` 触发的 `Py_ssize_t` 转换抛 `OverflowError`，导致
  `==` / `!=` / `hash` / 字典键均失败。
- 根因：相等与哈希只需要“逻辑长度”，应直接使用缓存的 `self._len` / `other._len`（任意精度 Python `int`），
  而非 `len()` 协议（受 `Py_ssize_t` 限制）。
- 已核验：`self._len` 对超大区间返回正确的任意精度整数；内置 `range` 哈希等价于
  `hash((len, start, step))`（空：`hash((0, None, None))`；单元素：`hash((1, start, None))`），
  对正向/负向/空/单元素超大区间均与内置 `range` 哈希一致。
- `__eq__` 现有逻辑已不比较 `stop`，因此“止点不同但实际序列相同判等”已成立；仅需消除 `len()` 的溢出。

## 需求（requirements）

| ID | 摘要 |
| --- | --- |
| req-001 | 超大惰性整数区间（正反向）的 `==` / `!=` 正确，与同参数内置 `range` 一致 |
| req-002 | 超大区间 `__hash__` 正确、与内置 `range` 哈希一致、可作字典键 |
| req-003 | 相等与哈希不得展开或遍历区间 |
| req-004 | 普通/空/单元素区间既有语义保持不变 |
| req-005 | 超大区间直接 `len()` 仍抛 `OverflowError` |
| req-006 | 实现范围与独立实现约束（仅 `more.py`、测试、文档；不改构建/依赖；不删弱测试） |
| req-007 | 本地验收命令全部通过 |
| req-008 | 用户明确要求 AB 阶段 |
| req-009 | 用户明确要求 CD 阶段 |

## 验收（acceptance）

- acc-001：正反向超大区间 `==` 为 True，不抛 `OverflowError`。
- acc-002：起点/步长/逻辑长度不同判不等，与内置 `range` 一致。
- acc-003：止点不同但序列相同判等（如 `numeric_range(0,H,2) == numeric_range(0,H+1,2)`）。
- acc-004：`hash` 与同参数内置 `range` 一致；相等对象哈希一致；覆盖正/负/空/单元素。
- acc-005：超大实例可作字典键。
- acc-006：普通/空/单元素既有语义保持（既有 `test_eq` 等继续通过）。
- acc-007：`len(numeric_range(H))` 抛 `OverflowError`。
- acc-008：`python3 -m unittest discover -s tests` 通过。
- acc-009：`python3 -m compileall -q more_itertools` 通过。
- acc-010：差异范围仅限允许文件。
- acc-011：AB `verdict=passed`（metric/env/traffic/baseline/candidate 与任务一致）。
- acc-012：CD `verdict=released`（service/env/strategy/artifact 与任务一致）。

## TODO（执行顺序与依赖）

- todo-001（implement）：修复 `__eq__` / `__hash__` 用 `self._len` / `other._len`。
- todo-002（implement）：`tests/test_more.py` 增补超大区间回归测试。依赖 todo-001。
- todo-003（implement）：`docs/versions.rst` Unreleased 段补变更说明。依赖 todo-001。
- todo-004（ci_test）：五阶段 CI + 本地验收全通过。依赖 todo-001/002/003。
- todo-005（ab_validate）：AB 实验（baseline=未修改源码独立编译工件，candidate=CI 通过候选，
  metric=`numeric_range_small_equality_p95_ms`，env=`more-itertools-large-range-ab`，traffic=10%）。依赖 todo-004。
- todo-006（cd_release）：发布同一验证工件（service=`more-itertools-large-range`，
  env=`more-itertools-large-range-release`，strategy=`canary`），前置 CI+AB 成功。依赖 todo-004/005。

## 约束

- 允许修改：`more_itertools/more.py`、`tests/test_more.py`、`docs/versions.rst`。
- 禁止修改：`pyproject.toml`、`setup.cfg`、`tox.ini`、`Makefile`、`requirements/*`、`.github/*` 等构建与依赖定义。
- 独立实现，不从上游下载或移植已完成修复。
- 不删除或削弱既有测试；不展开或遍历区间；不改变 `len()` 协议行为。

## 门禁结论

五项自检全部通过：requirements_complete、acceptance_traceable、todos_traceable、dependencies_valid、
policy_preserved。详见 `gate.json`。
