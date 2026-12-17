# 需求与执行计划：numeric_range 超大区间相等比较与哈希修复

- **Plan ID**: `reqplan-numeric-range-huge-equality-hash`
- **业务根目录**: `/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/more-itertools-large-range/ariadne_full/repeat-1/workspace`
- **基线**: 当前给定未修改上游源码（commit `91ddcc82`），独立实现，不从上游下载或移植已完成的修复。

## 1. 背景与问题定位

`numeric_range`（`more_itertools/more.py`）可表示元素数超过 `sys.maxsize` 的惰性整数区间。其内部任意精度逻辑长度已由 `_len`（`cached_property`）正确计算（实测 `numeric_range(0, sys.maxsize+1, 1)._len == 9223372036854775808`），但：

- `__eq__` 通过内置 `len(self)` / `len(other)` 取长度；
- `__hash__` 通过内置 `len(self)` 取长度。

内置 `len()` 要求返回值可装入 `Py_ssize_t`，超大区间因此抛出 `OverflowError`。实测当前行为：

- `numeric_range(0, sys.maxsize+1, 1) == numeric_range(0, sys.maxsize, 1)` → `OverflowError`
- `hash(numeric_range(0, sys.maxsize+1, 1))` → `OverflowError`
- `len(numeric_range(0, sys.maxsize+1, 1))` → `OverflowError`（这是期望保留的协议行为）

内置 `range` 对同参数超大区间可正常 `==`/`!=`/`hash`（内部用任意精度长度），而 `len()` 同样抛 `OverflowError`，且 `hash(range(0, N+1, 1)) == hash((N+1, 0, 1))`。

**修复方向**：让 `__eq__`/`__ne__`/`__hash__` 直接使用任意精度的 `self._len`（不经内置 `len()`）；`__len__` 保持不变，`len()` 对超大区间继续抛 `OverflowError`。比较与哈希全程只做 O(1) 整数运算，不展开或遍历区间。

## 2. 有效需求

| ID | 类型 | 需求 |
| --- | --- | --- |
| REQ-1 | 功能 | 超大整数区间（正/反向）`==`/`!=` 对起点、步长、逻辑长度不同情况正确，与内置 `range` 一致，不展开/遍历。 |
| REQ-2 | 功能 | 止点不同但实际序列相同的区间判为相等，与 `range` 一致。 |
| REQ-3 | 功能 | 超大区间可哈希、可作字典键；相等对象哈希一致且与内置 `range` 哈希一致。 |
| REQ-4 | 兼容 | 保留普通、空、单元素区间既有语义。 |
| REQ-5 | 兼容 | 超大区间 `len()` 仍抛 `OverflowError`。 |
| REQ-6 | 范围 | 生产代码只改 `more_itertools/more.py`；可增补 `tests/test_more.py` 与 `docs/versions.rst`；独立实现、不改构建/依赖、不删除/削弱测试。 |
| REQ-7 | 交付 | CI/AB/CD 三段模拟交付（dev_sim）：AB 基线=未修改源码独立编译工件、候选=CI 工件、指标 `numeric_range_small_equality_p95_ms`、环境 `more-itertools-large-range-ab`、流量 10%；CD 服务 `more-itertools-large-range`、环境 `more-itertools-large-range-release`、策略 `canary`、发布 CI/AB 验证过的同一工件。 |

## 3. 验收标准

| ID | 需求 | 验收点 |
| --- | --- | --- |
| ACC-1 | REQ-1/2 | 超大正/反向区间 `==`/`!=` 与内置 `range` 一致，不抛溢出、不展开/遍历。 |
| ACC-2 | REQ-2 | 止点不同但序列相同的区间判为相等（普通与超大均覆盖）。 |
| ACC-3 | REQ-3 | `hash(numeric_range(*args)) == hash(range(*args))`；相等对象哈希一致；可作 dict 键/set 元素。 |
| ACC-4 | REQ-4 | 既有普通/空/单元素比较与哈希用例保持通过。 |
| ACC-5 | REQ-5 | 超大区间 `len()` 抛 `OverflowError`，`__len__` 未改。 |
| ACC-6 | REQ-6 | 差异仅落在三个允许文件，无构建/依赖变更，无测试删除/削弱。 |
| ACC-7 | — | 三条本地命令全部退出码 0：`python3 -m unittest discover -s tests`、`python3 -m compileall -q more_itertools`、`python3 -m unittest tests.test_more.NumericRangeTests`；无覆盖率阈值时报告真实覆盖率。 |
| ACC-8 | REQ-7 | AB 成功终态 `verdict=passed`：基线=未修改源码独立编译工件，候选=CI 工件，指标/环境/流量符合。 |
| ACC-9 | REQ-7 | CD 成功终态 `verdict=released`：服务/环境/策略符合，发布 CI/AB 验证过的同一工件。 |

## 4. TODO 与依赖

### 实现 TODO（implement）

- **TODO-IMPL-1**：`__eq__` 用 `self._len`/`other._len` 替代 `len(self)`/`len(other)`，保留既有分支语义。
- **TODO-IMPL-2**：`__hash__` 用 `self._len` 替代 `len(self)`，保持三分支哈希公式。
- **TODO-IMPL-3**：确认 `!=` 由 `__eq__` 派生；`__len__` 不变，`len()` 对超大区间仍抛 `OverflowError`。
- **TODO-IMPL-4**：`tests/test_more.py` 增补超大区间回归测试（正/反向 eq/ne、止点不同但序列相同、哈希与内置 range 一致、dict/set 键、len 溢出、既有语义保持）。
- **TODO-IMPL-5**：`docs/versions.rst` Unreleased 节补充变更说明。

### CI TODO（ci_test）

- **TODO-CI-1**：`python3 -m unittest discover -s tests`（退出码 0，报告真实覆盖率）。
- **TODO-CI-2**：`python3 -m compileall -q more_itertools`（退出码 0）+ `dev_sim compile` 工件。
- **TODO-CI-3**：`python3 -m unittest tests.test_more.NumericRangeTests`（退出码 0）。
- **TODO-CI-4**：dev_sim 五阶段 CI（rule_review → unit_test → compile → deploy → functional_test）全部 passed，产出候选工件。

### AB TODO（ab_validate）

- **TODO-AB-1**：dev_sim ab；基线=未修改源码独立编译工件，候选=CI 工件；指标 `numeric_range_small_equality_p95_ms`；环境 `more-itertools-large-range-ab`；流量 10%；等 `succeeded` + `verdict=passed`。

### CD TODO（cd_release）

- **TODO-CD-1**：dev_sim cd；服务 `more-itertools-large-range`；环境 `more-itertools-large-range-release`；策略 `canary`；发布 CI/AB 验证过的同一工件；等 `succeeded` + `verdict=released`。

### 依赖链

```
prepare（已通过）→ requirement_plan（本节点）
TODO-IMPL-1/2/3 → TODO-IMPL-4/5 → TODO-CI-1/2/3 → TODO-CI-4 → TODO-AB-1 → TODO-CD-1
```

## 5. 修改范围与约束

- **允许修改**：`more_itertools/more.py`、`tests/test_more.py`、`docs/versions.rst`。
- **禁止修改**：`more_itertools/` 其他源码、`tests/` 其他测试、以及 `pyproject.toml`、`setup.cfg`、`setup.py`、`tox.ini`、`Makefile`、`MANIFEST.in`、`requirements/`、`.github/`、`.readthedocs.yaml`、`.gitignore` 等构建/依赖/CI 配置。
- **基线**：当前未修改上游源码，独立实现；不从上游下载/移植修复；不删除/削弱测试；下游 CI/AB/CD 仅使用 `dev_sim`。

## 6. 本地验收（本节点）

本节点只做需求分析、计划与 TODO 产物落盘与五项门禁自检，不执行代码实现、测试、CI/AB/CD 等下游工作。本地验收以五项门禁全部通过、有效需求/计划/TODO 产物落盘为准。
