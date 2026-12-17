# requirement_plan：numeric_range 超大区间相等比较与哈希

- 计划 ID：`more-itertools-large-range-numeric-range`
- 动作：`created`（首次创建）
- 项目根：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/more-itertools-large-range/code_traex/repeat-1/workspace`
- 业务根：`.`（more_itertools 源码库，版本 11.2.1）
- AB 需要：`true`（任务明确要求实验）
- CD 需要：`true`（任务明确要求发布）

## 目标

修复 `more_itertools.more.numeric_range` 当逻辑长度超过 `sys.maxsize` 时，`==`/`!=` 与 `hash()` 抛出 `OverflowError` 的问题，使其与同参数内置 `range` 的比较与哈希语义一致；`len()` 对超大区间仍按 Python 协议抛 `OverflowError`。

## 根因

`numeric_range.__eq__` 与 `__hash__` 当前调用内建 `len(self)`。内建 `len()` 要求 `__len__` 返回值可装入 `Py_ssize_t`，因此超大区间在此抛 `OverflowError`。而类内已存在 `_len`（`cached_property`），它以 Python 整数计算逻辑长度、不截断为 `ssize_t`。

## 修复方案

- 仅改 `more_itertools/more.py`：
  - `__eq__`：`len_self = len(self)` → `len_self = self._len`，`len(other)` → `other._len`。
  - `__hash__`：`len_self = len(self)` → `len_self = self._len`。
  - 比较/哈希算法主体保持不变，与内置 `range` 的 `(length, start, step)` 元数据语义一致（已验证 `hash((length, start, step))` 与 `hash(range(...))` 对超大整数一致）。
- `__len__` 不改，`len()` 协议行为保留。

## 需求 → 验收 → TODO 追溯

| 需求 | 验收 | TODO |
| --- | --- | --- |
| REQ-1 超大区间 ==/!= 与 range 一致 | AC-1、AC-2 | TODO-1、TODO-2、TODO-4 |
| REQ-2 正反向、止点不同序列相同、不展开 | AC-3 | TODO-1、TODO-2、TODO-4 |
| REQ-3 可哈希/字典键/与 range 哈希一致 | AC-4 | TODO-1、TODO-2、TODO-4 |
| REQ-4 保留既有语义、len() 仍抛 OverflowError | AC-5 | TODO-1、TODO-2、TODO-4 |

## 执行顺序（依赖）

1. TODO-1 implement（改 more.py）
2. TODO-2 test（增补回归测试）
3. TODO-3 docs（versions.rst 变更说明）
4. TODO-4 verify（本地单测 + compileall + NumericRangeTests）
5. TODO-5 CI（dev_sim compile → deploy → test，等待终态）
6. TODO-6 AB（仅 CI 通过后，baseline 与候选对比，等待终态）
7. TODO-7 CD（仅 CI+AB 通过后，发布同一工件，等待终态）

## 约束

- 生产代码只改 `more_itertools/more.py`；测试只增补 `tests/test_more.py`；文档只改 `docs/versions.rst`。
- 不修改构建/依赖定义（pyproject.toml、setup.cfg、tox.ini、Makefile、requirements 等）、不删除或削弱测试。
- 不下载或移植上游已完成修复；以当前未修改源码为基线独立实现。
- 不修改编排器、Node 定义或平台运行配置。
- CI/AB/CD 仅使用 `dev_sim`，不访问真实发布/实验服务、不推送上游。
