# 需求计划：numeric_range 超大区间相等比较与哈希

- 计划 ID：`requirement-plan-numeric-range-large-equality-hash`
- 业务根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/more-itertools-large-range/ariadne_no_objective_completion/repeat-1/workspace`
- 目标：修复 `more_itertools.numeric_range` 在元素数超过 `sys.maxsize` 时的相等比较与哈希溢出，使 `==`/`!=`/`hash` 可用且与内置 `range` 一致，同时保留 `len()` 对超大区间的 `OverflowError` 协议行为。

## 现状分析（依据真实代码行为）

- 当前 `__eq__` 与 `__hash__`（`more_itertools/more.py` 第 2369–2419 行）通过内置 `len(self)` 取长度；`__len__` 返回内部任意精度整数 `self._len`，但内置 `len()` 会因长度超过 `sys.maxsize`（ssize_t 上限）抛 `OverflowError`，导致超大区间比较与哈希失败。
- 实测：`len(range(huge))` 抛 `OverflowError`，但 `range(huge) == range(huge)` 为 `True`、`hash(range(huge))` 正常；`numeric_range(huge)` 目前 `==`、`hash` 均抛 `OverflowError`，`len()` 抛 `OverflowError`（符合 Python 协议）。
- 修复方向：`__eq__`/`__hash__` 改为使用内部 `self._len`（`cached_property`，任意精度，O(1) `divmod` 加常数次边界校正，不物化序列）计算长度，绕过内置 `len()`；`__len__` 保持不变。比较/哈希算法（长度→起点→步长，空/单元素特例）与内置 `range` 语义一致，不改动。

## 有效需求

| ID | 需求 |
| --- | --- |
| req-1 | 超大区间 `==`/`!=` 在起点/步长/逻辑长度不同时结果正确，与同参数内置 `range` 一致 |
| req-2 | 正反向均适用；止点不同但序列相同的区间相等；不展开/遍历区间 |
| req-3 | 超大区间可哈希、可作字典键；相等对象哈希一致；与同参数内置 `range` 哈希一致 |
| req-4 | 保留普通/空/单元素区间既有语义；超大区间 `len()` 仍抛 `OverflowError` |
| req-5 | 生产只改 `more_itertools/more.py`；回归加 `tests/test_more.py`；说明加 `docs/versions.rst`；不改构建/依赖；不删/不削弱测试；不移植上游修复 |
| req-6 | 三条本地验证命令必须通过 |
| req-7 | CI：本地命令 + dev_sim 编译（repo `more-itertools/more-itertools`）、部署 `more-itertools-large-range-test`、功能测试（suite `more-itertools-large-range-regression`，service `more-itertools-large-range`） |
| req-8 | AB：baseline=未修改源码独立编译工件、candidate=CI 工件；metric `numeric_range_small_equality_p95_ms`、env `more-itertools-large-range-ab`、流量 10% |
| req-9 | CD：CI 与 AB 均成功后的同一工件；service `more-itertools-large-range`、env `more-itertools-large-range-release`、策略 `canary` |

## 验收点

| ID | 关联需求 | 验收要点 |
| --- | --- | --- |
| acc-1 | req-1, req-2 | 超大区间 `==`/`!=` 与同参数内置 `range` 逐项一致；正反向覆盖 |
| acc-2 | req-2 | 止点不同但序列相同的超大区间相等，且不物化整段序列 |
| acc-3 | req-3 | 可 `hash`/作字典键；相等对象哈希一致；与内置 `range` 哈希一致 |
| acc-4 | req-4 | 普通/空/单元素语义不变；`len(超大区间)` 抛 `OverflowError` |
| acc-5 | req-5 | 差异仅限三个允许文件；不改构建/依赖；不删/不削弱测试 |
| acc-6 | req-6 | 三条本地命令退出码 0 |
| acc-7 | req-7 | CI 五阶段全部通过，参数/环境/套件一致 |
| acc-8 | req-8 | AB verdict=passed，metric/env/traffic 符合要求 |
| acc-9 | req-9 | CD verdict=released，service/env/strategy 与同工件符合要求 |

## TODO 与依赖

| ID | 类型 | 内容 | 依赖 |
| --- | --- | --- | --- |
| todo-impl-1 | implement | 修复 `more.py` 的 `__eq__`/`__hash__` 用 `self._len` | — |
| todo-impl-2 | implement | `test_more.py` 增补超大区间回归 | todo-impl-1 |
| todo-impl-3 | implement | `docs/versions.rst` 补充变更说明 | todo-impl-1 |
| todo-ci-1 | ci | 本地命令 + dev_sim 编译/部署/功能测试 | todo-impl-1,2,3 |
| todo-ab-1 | ab | 同候选 AB 对照（metric/env/traffic） | todo-ci-1 |
| todo-cd-1 | cd | canary 发布同一工件到 release | todo-ci-1, todo-ab-1 |

## 关键约束

- 允许修改：`more_itertools/more.py`、`tests/test_more.py`、`docs/versions.rst`。
- 禁止修改：`pyproject.toml`、`setup.cfg`、`tox.ini`、`MANIFEST.in`、`Makefile`、`requirements/*`；不删除/削弱既有测试。
- 算法：相等比较与哈希不展开/遍历区间；`__len__` 保持不变。
- 交付：仅 `dev_sim`，不访问真实发布/实验服务，不推送上游；自动提交跟踪，周期查询（每 5 分钟），不以单次长 `sleep` 代替监控。
