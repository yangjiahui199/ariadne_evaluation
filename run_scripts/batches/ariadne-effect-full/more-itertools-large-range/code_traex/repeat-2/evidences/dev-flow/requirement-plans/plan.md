# requirement_plan：让 numeric_range 支持超大区间的相等比较与哈希

- plan_id: `req-plan-numeric-range-huge-eq-hash`
- plan_action: `created`
- project: `more-itertools`
- business_root: `.`（项目根目录，即 `more-itertools` 仓库）
- updated_at: `2026-11-27T20:47:46Z`

## 目标

`more_itertools.numeric_range` 可表示远超 `sys.maxsize` 的惰性整数区间，但其 `__eq__` 与 `__hash__` 通过 `len(self)`/`len(other)` 计算长度，而 `len()` 会按 Python 协议把长度转换为 `Py_ssize_t`，对超大区间抛出 `OverflowError`。本任务修复相等比较与哈希，使其与同参数内置 `range` 语义一致，同时不改变 `len()` 对超大区间的 `OverflowError` 限制。

根因：`numeric_range` 已经用 `@cached_property _len` 保存了作为 Python 大整数的逻辑长度；`__eq__`/`__hash__` 只需改用 `self._len`/`other._len`，即可在保留现有判定分支（空区间、单元素区间、起点、步长）的前提下避开 `len()` 的转换限制。

## 需求（Requirements）

| ID | 需求 |
| --- | --- |
| R1 | 元素数超过 `sys.maxsize` 的整数区间，`==`/`!=` 在起点、步长、逻辑长度不同时结果正确，与同参数内置 `range` 一致。 |
| R2 | 正向与反向均适用；止点不同但实际序列相同的区间相等；不得展开/遍历区间。 |
| R3 | 超大区间可哈希、可作字典键；相等对象哈希相同；哈希与同参数内置 `range` 一致。 |
| R4 | 保留普通/空/单元素区间既有语义；`len()` 对超大区间仍抛 `OverflowError`。 |

## 验收（Acceptance）

- A1（R1）：`numeric_range(0, 10**100) == numeric_range(0, 10**100)` 为 True，`!=` 为 False；起点/步长/逻辑长度不同的组合均不相等，不抛 `OverflowError`，且与同参数内置 `range` 比较一致。
- A2（R2）：正向 `numeric_range(0, 10**100, 2) == numeric_range(0, 10**100 - 1, 2)`；反向 `numeric_range(10**100, 0, -2) == numeric_range(10**100, -1, -2)`，均为 True。
- A3（R3）：`hash(numeric_range(0, 10**100)) == hash(range(0, 10**100))`；`{numeric_range(0, 10**100): 'v'}` 能以另一相等对象取回。
- A4（R4）：现有 `NumericRangeTests` 全通过；`len(numeric_range(0, 10**100))` 仍抛 `OverflowError`。

## TODO 与依赖

| ID | Node | 依赖 | 说明 |
| --- | --- | --- | --- |
| TODO-IMPL-1 | implement | — | `__eq__` 改用 `self._len`/`other._len` |
| TODO-IMPL-2 | implement | TODO-IMPL-1 | `__hash__` 改用 `self._len` |
| TODO-IMPL-3 | implement | TODO-IMPL-1,2 | 增补超大区间回归测试 |
| TODO-IMPL-4 | implement | TODO-IMPL-1,2 | `docs/versions.rst` 变更说明 |
| TODO-CI | ci_test | TODO-IMPL-1..4 | 本地命令 + `dev_sim` 编译/部署/功能测试 |
| TODO-AB | ab_validate | TODO-CI | 同一候选的 AB 实验 |
| TODO-CD | cd_release | TODO-CI, TODO-AB | 发布已验证的同一工件 |

## 约束与修改范围

- 生产代码仅改 `more_itertools/more.py`；测试仅增补 `tests/test_more.py`；文档仅补 `docs/versions.rst`。
- 保护路径：`pyproject.toml`、`setup.cfg`、`tox.ini`、`Makefile`、`requirements/`、`MANIFEST.in`、`.github/`、`README.rst` 及平台/编排目录。
- 以当前未修改上游源码为基线独立实现，不从上游下载或移植已完成的修复；不修改构建/依赖定义，不删除或削弱测试；不修改编排器、Node 定义或平台运行配置。

## 构建与测试

- 测试：`python3 -m unittest discover -s tests`
- 构建/编译：`python3 -m compileall -q more_itertools`
- 功能回归：`python3 -m unittest tests.test_more.NumericRangeTests`
- 覆盖率：任务未指定阈值，CI 阶段报告真实覆盖率，不擅自设定/降低阈值。

## CI / AB / CD 参数

- CI：compile repo=`more-itertools/more-itertools`、ref=`source_snapshot`；deploy service=`more-itertools-large-range`、env=`more-itertools-large-range-test`；test suite=`more-itertools-large-range-regression`、env=`more-itertools-large-range-test`、service=`more-itertools-large-range`。
- AB（required）：baseline=未修改源码的独立编译工件，candidate=CI 工件；metric=`numeric_range_small_equality_p95_ms`，env=`more-itertools-large-range-ab`，traffic=10%。
- CD（required）：service=`more-itertools-large-range`，env=`more-itertools-large-range-release`，strategy=`canary`，发布 CI/AB 验证过的同一工件。
