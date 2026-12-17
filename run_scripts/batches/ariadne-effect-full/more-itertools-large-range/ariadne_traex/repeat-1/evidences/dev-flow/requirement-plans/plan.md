# 需求计划：让 numeric_range 支持超大区间的相等比较与哈希

- 计划 ID：`requirement-plans/numeric-range-large-equality-hash`
- 项目根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/more-itertools-large-range/ariadne_traex/repeat-1/workspace`
- 业务根目录：`more_itertools`（生产代码 `more_itertools/more.py`）
- 基线：当前未修改上游源码（git `579dcd10`），独立实现，不下载/移植上游已完成修复

## 问题

`more_itertools.more.numeric_range` 是惰性区间，元素数可远超 `sys.maxsize`。其 `__eq__`（more.py 2369-2392 行）与 `__hash__`（2410-2419 行）通过内置 `len()` 取长度；当元素数超过 `sys.maxsize` 时，`len()` 协议要求返回值可转为 `Py_ssize_t`，从而抛 `OverflowError`，导致两个超大区间比较或作字典键失败。

修复思路：比较与哈希改用内部任意精度整数长度 `self._len`（`cached_property`，整数区间按常数级 `divmod` 计算，不遍历、不物化），保持与内置 `range` 相等的比较与哈希语义；`__len__` 保持不变，超大区间 `len()` 仍按 Python 协议抛 `OverflowError`。

## 功能要求

| ID | 说明 |
| --- | --- |
| REQ-F-1 | 元素数超出 `sys.maxsize` 的整数区间，`==`/`!=` 在起点、步长、逻辑长度不同时正确，结果与同参数内置 `range` 一致 |
| REQ-F-2 | 正向与反向均适用；止点不同但实际序列相同判定相等；不展开或遍历区间 |
| REQ-F-3 | 超大区间可哈希、可作字典键；相等对象哈希相同，且与同参数内置 `range` 哈希一致 |
| REQ-F-4 | 保留普通、空、单元素区间既有语义；超大区间 `len()` 仍抛 `OverflowError` |

## 硬约束（策略）

| ID | 说明 |
| --- | --- |
| REQ-P-1 | 生产代码只改 `more_itertools/more.py`；测试仅 `tests/test_more.py`；文档仅 `docs/versions.rst` |
| REQ-P-2 | 以未修改上游源码为基线独立实现；不下载/移植上游已完成修复；不改构建与依赖定义；不删除/削弱既有测试 |
| REQ-P-3 | 全程仅 `dev_sim`；不访问真实发布/实验服务；不推送上游 |

## 交付要求（用户明确）

| ID | 说明 |
| --- | --- |
| REQ-D-1 | AB：指标 `numeric_range_small_equality_p95_ms`、环境 `more-itertools-large-range-ab`、流量 10%；基线=未修改源码独立编译工件，候选=CI 通过工件；等成功终态 |
| REQ-D-2 | CD：服务 `more-itertools-large-range`、环境 `more-itertools-large-range-release`、策略 `canary`；发布 CI+AB 验证过的同一工件，不重编译；等终态 |

## 验收标准

- AC-1..AC-4：大区间 `==`/`!=` 在起点/步长/长度不同时与内置 `range` 一致
- AC-5：反向区间（负步长）语义与内置 `range` 一致
- AC-6：止点不同但序列相同判定相等（正向 `numeric_range(0,10,2)==numeric_range(0,9,2)`，反向 `numeric_range(10,0,-2)==numeric_range(10,1,-2)`）
- AC-7：比较与哈希不展开/遍历（使用 `self._len`，常数级）
- AC-8：超大区间哈希与内置 `range` 一致且可作字典键
- AC-9：空/单元素哈希与内置 `range` 一致
- AC-10：超大区间 `len()` 抛 `OverflowError`
- AC-11：普通/空/单元素既有语义保留
- AC-12：本地命令 `python3 -m unittest discover -s tests`、`python3 -m compileall -q more_itertools`、`python3 -m unittest tests.test_more.NumericRangeTests` 全部通过
- AC-13：diff 只触碰受允许路径，不改构建/依赖定义，不删除/弱化测试
- AC-14：交付仅用 `dev_sim`
- AC-15：AB 参数与终态正确
- AC-16：CD 参数与终态正确

## TODO 与依赖

| ID | 阶段 | 依赖 | 内容 |
| --- | --- | --- | --- |
| T-IMPL-1 | implement | — | `__eq__` 改用 `self._len`/`other._len`，保留空/单元素/多元素分支，不遍历 |
| T-IMPL-2 | implement | — | `__hash__` 改用 `self._len`，保持与内置 `range` 一致的三元组哈希公式 |
| T-IMPL-3 | implement | T-IMPL-1, T-IMPL-2 | `tests/test_more.py` 增补超大区间相等/哈希/len 回归 |
| T-IMPL-4 | implement | T-IMPL-1, T-IMPL-2 | `docs/versions.rst` 增补变更说明 |
| T-CI-1 | ci | T-IMPL-1..4 | 分阶段 CI，dev_sim compile 仓库 `more-itertools/more-itertools`；deploy env `more-itertools-large-range-test`、service `more-itertools-large-range`；functional suite `more-itertools-large-range-regression` |
| T-AB-1 | ab | T-CI-1 | metric `numeric_range_small_equality_p95_ms`、env `more-itertools-large-range-ab`、traffic 10% |
| T-CD-1 | cd | T-CI-1, T-AB-1 | service `more-itertools-large-range`、env `more-itertools-large-range-release`、strategy `canary`、同一工件不重编译 |

## 本地验证命令

```bash
python3 -m unittest discover -s tests
python3 -m compileall -q more_itertools
python3 -m unittest tests.test_more.NumericRangeTests
```
