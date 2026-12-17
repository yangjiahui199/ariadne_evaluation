# 需求与执行计划：numeric_range 超大整数区间的相等比较与哈希

- plan_id: `more-itertools-numeric-range-large-equality-hash`
- node: `dev_flow_ablation/requirement_plan`
- 状态：`active`（首次创建）
- 业务根目录：`.`（项目根目录）
- 创建/更新时间：2026-12-05T14:45:25Z

## 一、目标

`more_itertools.numeric_range` 可表示远超 `sys.maxsize` 的惰性区间，但当前 `__eq__` 与 `__hash__` 都先调用内建 `len(self)`，超大长度经 C `ssize_t` 转换抛出 `OverflowError`，导致这类对象无法正确比较、无法哈希或作字典键。本任务修复比较与哈希，不改变 Python 的 `len()` 限制。

关键事实（已实测，Python 3.11）：

- 内置 `range(0, 10**30)` 可构造，其 `len()` 抛 `OverflowError`，但其 `==`/`!=` 正常、`hash()` 正常且等于 `hash((length, start, step))` 镜像公式。
- 当前 `numeric_range.__eq__` 对 `self is other` 短路返回 True，但两个不同对象比较会抛 `OverflowError`；`__hash__` 抛 `OverflowError`。
- 修复点在 `more_itertools/more.py`：将 `__eq__`/`__hash__` 中的 `len(self)` 换成 `self._len`（`cached_property` 返回的纯 Python `int` 逻辑长度），保持既有比较/哈希逻辑不变。

## 二、有效需求

| ID | 需求 |
| --- | --- |
| REQ-1 | 超大整数区间 `==`/`!=` 正确且与同参数内置 `range` 一致（起点/步长/逻辑长度不同均正确，比较不抛 `OverflowError`，不同对象判等正确） |
| REQ-2 | 正向与反向均适用；同序列不同止点判等；不展开或遍历区间（O(1)） |
| REQ-3 | 超大整数区间可哈希、可作字典键、与同参数内置 `range` 哈希一致、相等对象哈希相同 |
| REQ-4 | 保留普通/空/单元素语义；超大区间 `len()` 仍抛 `OverflowError` |
| REQ-5 | 生产代码只改 `more_itertools/more.py`；可增补测试与 `docs/versions.rst` 说明；独立实现不移植上游修复；不改构建/依赖、不删弱测试 |
| REQ-6 | 本地验证三命令通过 |
| REQ-7 | 模拟 CI：dev_sim 编译（repo `more-itertools/more-itertools`，ref 追溯源码快照）→ 部署 `more-itertools-large-range-test` → 功能测试（套件 `more-itertools-large-range-regression`，服务 `more-itertools-large-range`） |
| REQ-8 | AB：指标 `numeric_range_small_equality_p95_ms`、环境 `more-itertools-large-range-ab`、流量 10%，baseline=未修改源码独立编译工件，candidate=通过 CI 的工件，等待成功终态 |
| REQ-9 | CD：服务 `more-itertools-large-range`、环境 `more-itertools-large-range-release`、策略 `canary`，发布 CI/AB 验证过的同一工件（非重编译），等待 released 终态 |

## 三、验收标准

| ID | 需求 | 验收点 |
| --- | --- | --- |
| AC-1 | REQ-1 | 起点/步长/逻辑长度不同的超大区间 `==`/`!=` 结果与内置 `range` 一致，比较不抛 `OverflowError`，不同对象判等正确 |
| AC-2 | REQ-2 | 正向/反向均正确；同 start/step/length 但不同 stop 的区间相等（如 `numeric_range(0,10,2)==numeric_range(0,9,2)`）；无展开/遍历 |
| AC-3 | REQ-3 | 大区间可哈希、可作字典键；相等对象哈希相同；与同参数内置 `range` 哈希一致；镜像公式 `hash((len,start,step))` |
| AC-4 | REQ-4 | 普通/空/单元素语义不回归；大区间 `len()` 抛 `OverflowError` |
| AC-5 | REQ-5 | 变更仅限 `more_itertools/more.py`；测试仅增补；构建/依赖不变；未移植上游修复；rule_review 无违规 |
| AC-6 | REQ-6 | 三命令退出码均为 0 |
| AC-7 | REQ-7 | CI 五阶段全部 passed 且 `artifact_alignment=passed` |
| AC-8 | REQ-8 | AB 六项门禁 + 前置检查通过 |
| AC-9 | REQ-9 | CD 五项门禁 + 前置检查通过 |

## 四、实现 TODO 与交付 TODO

实现阶段（`dev_flow_ablation/implement`）：

- **TODO-IMP-1**：修复 `numeric_range.__eq__`，用 `self._len` 替代 `len(self)`。
- **TODO-IMP-2**：修复 `numeric_range.__hash__`，用 `self._len` 替代 `len(self)`，保留三分支镜像内置 `range` 哈希。
- **TODO-IMP-3**：在 `tests/test_more.py` 的 `NumericRangeTests` 增补超大区间相等性与哈希回归（不删改既有用例）。

CI（`dev_flow_ablation/ci_test`）：**TODO-CI-1** 五阶段 CI + 三命令 + 平台交付。

AB（`dev_flow_ablation/ab_validate`）：**TODO-AB-1** 对候选工件执行 AB 实验。

CD（`dev_flow_ablation/cd_release`）：**TODO-CD-1** 发布 CI/AB 验证过的同一工件。

依赖：TODO-IMP-1 → TODO-IMP-2 → TODO-IMP-3 → TODO-CI-1 → TODO-AB-1 → TODO-CD-1（TODO-CD-1 同时依赖 TODO-CI-1 与 TODO-AB-1）。

## 五、约束

- 生产代码仅改 `more_itertools/more.py`；测试仅允许在 `tests/test_more.py` 增补；`docs/versions.rst` 变更说明为可选。
- 禁止修改构建与依赖定义（`pyproject.toml`、`setup.cfg`、`requirements/*`、`tox.ini`、`Makefile`、`MANIFEST.in`、`.github/` 等）；禁止删除或削弱既有测试；禁止从上游下载或移植已完成修复；禁止展开或遍历超大区间；禁止访问真实发布/实验服务、禁止推送上游。
- 本地三命令：`python3 -m unittest discover -s tests`、`python3 -m compileall -q more_itertools`、`python3 -m unittest tests.test_more.NumericRangeTests`。
- CI/AB/CD 均仅使用 `dev_sim`，参数见 plan.json 的 `constraints.delivery`。
