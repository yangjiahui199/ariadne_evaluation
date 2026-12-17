# numeric_range 支持超大区间的相等比较与哈希

- 计划 ID：`numeric-range-equality-hash-large-range`
- 业务根目录：`.`（项目根 `/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/more-itertools-large-range/ariadne_traex/repeat-2/workspace`）
- 基线：当前给定的未修改上游源码（git 基线 `2be956fc Benchmark baseline`）；独立实现，不下载/移植上游已完成修复。

## 背景与目标

`numeric_range`（`more_itertools/more.py`）可以表示远超 `sys.maxsize` 的惰性整数区间，但当前 `__eq__` 与 `__hash__` 内部调用 `len(self)`。对超大区间而言，`len()` 走 CPython 的内置 `len()` 协议，`__len__` 返回超过 `Py_ssize_t` 上限的逻辑长度，从而抛 `OverflowError`，导致比较与哈希失败。

修复方式：`__eq__`/`__hash__` 改用内部缓存逻辑长度 `self._len`（普通 Python int，不经过 `len()` 的溢出检查），保持与内置 `range` 一致的判定与哈希约定；`len()` 本身保持不变，超大区间直接 `len()` 仍抛 `OverflowError`。

## 需求

| ID | 需求 |
| --- | --- |
| REQ-EQ | 元素数超出 `sys.maxsize` 的整数区间 `==`/`!=` 正确，结果与同参数内置 `range` 一致；正向/反向（负步长）均适用；不同止点但实际序列相同判定相等；不展开/遍历区间（O(1) 代数判定）。 |
| REQ-HASH | 超大整数区间可哈希、可作字典键；相等对象哈希一致；与同参数内置 `range` 哈希一致（`(len, start, step)` 约定）。 |
| REQ-PRESERVE | 保留普通/空/单元素区间既有语义；超大区间直接 `len()` 仍抛 `OverflowError`。 |

## 验收标准

| ID | 标准 |
| --- | --- |
| AC-EQ-HUGE | `big=10**30`：`numeric_range(0,big)==numeric_range(0,big,1)` 为 True，`!=` 步长不同为 True，步长不同比较为 False；不抛 `OverflowError`，且与同参数内置 `range` 结论一致。 |
| AC-EQ-VARIANTS | 覆盖起点不同、逻辑长度不同、反向负步长、不同止点但同序列，结论均与内置 `range` 一致。 |
| AC-EQ-NO-EXPAND | `__eq__` 仅用 `start/stop/step` 与 `_len` 常数时间判定，不调用 `__iter__`/`list()`/逐项比较。 |
| AC-HASH-CONSISTENT | `hash(numeric_range(0,big))==hash(range(0,big))`；相等对象哈希一致；可作字典键。 |
| AC-PRESERVE-NORMAL | 既有 `NumericRangeTests` 全通过，普通/空/单元素语义不变。 |
| AC-PRESERVE-LEN | `len(numeric_range(0,big))` 抛 `OverflowError`，与 `len(range(0,big))` 一致。 |

## 实现 TODO

| ID | 类型 | 内容 | 依赖 |
| --- | --- | --- | --- |
| TODO-IMP-1 | implement | `__eq__` 改用 `self._len`/`other._len`，保持判定顺序与内置 `range` 一致，不展开。 | - |
| TODO-IMP-2 | implement | `__hash__` 改用 `self._len`，保持三分支哈希约定与内置 `range` 一致。 | - |
| TODO-IMP-3 | test | `NumericRangeTests` 增补超大区间 `==`/`!=`/hash/字典键/`len()` 回归（含边界），仅增补不削弱。 | TODO-IMP-1, TODO-IMP-2 |
| TODO-IMP-4 | docs（可选） | `docs/versions.rst` Unreleased 段补充变更说明。 | TODO-IMP-1, TODO-IMP-2 |

## CI / AB / CD TODO

| ID | 节点 | 内容 | 依赖 |
| --- | --- | --- | --- |
| TODO-CI-1 | ci_test | 完整五阶段 CI：本地 `python3 -m unittest discover -s tests`、`python3 -m compileall -q more_itertools`、`python3 -m unittest tests.test_more.NumericRangeTests`；dev_sim compile repo `more-itertools/more-itertools` → deploy env `more-itertools-large-range-test` → test suite `more-itertools-large-range-regression`、service `more-itertools-large-range`。 | TODO-IMP-1/2/3 |
| TODO-AB-1 | ab_validate | 仅 CI 全通过后：baseline=未修改源码独立编译工件，candidate=CI 通过工件；metric `numeric_range_small_equality_p95_ms`、env `more-itertools-large-range-ab`、traffic 10%。 | TODO-CI-1 |
| TODO-CD-1 | cd_release | 仅 CI 与 AB 均成功后：发布上一阶段验证过的同一工件（不重编译）；service `more-itertools-large-range`、env `more-itertools-large-range-release`、strategy `canary`。 | TODO-CI-1, TODO-AB-1 |

## 约束

- 允许修改：`more_itertools/more.py`、`tests/test_more.py`；可选 `docs/versions.rst`。
- 保护：`pyproject.toml`、`setup.cfg`、`tox.ini`、`Makefile`、`MANIFEST.in`、`requirements/`、其他源码/测试文件等一律不改。
- 不修改构建与依赖定义；不删除或削弱测试；独立实现，不移植上游修复。
- CI/AB/CD 平台任务只允许 `dev_sim`，不访问真实发布/实验服务，不推送上游；自动提交跟踪，可恢复失败先查证继续，等待用周期查询。
- 不改变 `len()` 限制：超大区间直接 `len()` 仍抛 `OverflowError`。

## 节点依赖

`prepare → requirement_plan → implement → ci_test → ab_validate → cd_release`；AB/CD 仅因用户明确要求而启用（用户已给出指标/环境/流量与服务/环境/策略）。
