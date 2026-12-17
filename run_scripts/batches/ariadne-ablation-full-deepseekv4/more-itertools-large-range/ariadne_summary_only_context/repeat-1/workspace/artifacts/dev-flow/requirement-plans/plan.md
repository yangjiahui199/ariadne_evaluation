# 需求与执行计划：numeric_range 超大整数区间的 ==/!= 与哈希

> plan_id: `numeric-range-large-eq-hash`　·　plan_action: created　·　上游 prepare: succeeded

## 目标（一句话）

让 `more_itertools/more.py` 的 `numeric_range` 对元素数超过 `sys.maxsize` 的超大整数区间正常支持 `==`/`!=` 与哈希、可作字典键并与同参数内置 `range` 一致，同时保留 `len()` 对超大区间抛 `OverflowError` 的既有语义。

## 根因

`numeric_range.__eq__` 与 `__hash__` 内部调用内置 `len(self)`。`__len__` 返回的是任意精度整数 `self._len`，当区间元素数超过 `sys.maxsize` 时，CPython 内置 `len()` 会把返回值转为 `Py_ssize_t` 而抛
`OverflowError: cannot fit 'int' into an index-sized integer`，导致 `==`/`!=`/`hash`/作字典键全部失败。

修复方式：`__eq__`/`__hash__` 改用内部任意精度长度 `self._len`，绕过内置 `len()` 的 size_t 上限检查；相等与哈希算法不变。`__len__` 保持原样，使公开 `len()` 继续对超大区间抛 `OverflowError`。

## 有效需求

- R1 超大区间 `==`/`!=` 可用，相等语义与同参数内置 `range` 一致（长度→起点→步长）。
- R2 超大区间可哈希，哈希值与同参数内置 `range` 一致。
- R3 超大区间可作字典键，相等对象键查找命中。
- R4 保留 `len()` 对超大区间抛 `OverflowError` 的语义（`__len__` 不变）。
- R5 正向与反向超大区间均满足 R1–R3。
- R6 `==`/`!=` 与哈希常量时间完成，不展开/遍历区间。
- R7 普通、空、单元素区间语义不变。
- R8 变更范围仅限 `more_itertools/more.py`（`__eq__`/`__hash__`），可补 `tests/test_more.py`、`docs/versions.rst`。

## 验收标准

| ID | 验收点 | 覆盖需求 |
| --- | --- | --- |
| A1 | `numeric_range(0, sys.maxsize+1, 1) == 同参数` 为 True，`!=` 为 False | R1 R5 R6 |
| A2 | 长度不同的超大区间 `!=` 为 True | R1 |
| A3 | 反向超大区间自比较相等 | R1 R5 |
| A4 | 正/反向超大区间哈希 == 同参数 `range` 哈希 | R2 R5 |
| A5 | 超大区间可作字典键且命中 | R3 |
| A6 | 止点不同但序列相同的大区间相等且哈希一致 | R1 R3 R6 |
| A7 | `len(超大区间)` 抛 `OverflowError` | R4 |
| A8 | 既有 `NumericRangeTests` 通过；空/单元素哈希语义不变 | R7 |
| A9 | 变更仅落在 more.py / test_more.py / versions.rst | R8 |

## 实现 TODO

- T1（implement）改 `__eq__`：`len()` → `self._len`/`other._len`，相等算法不变。
- T2（implement）改 `__hash__`：`len()` → `self._len`，三态哈希算法不变。
- T3（implement）保持 `__len__` 原样，不新增截断/显式分支。
- T4（implement）在 `NumericRangeTests` 新增超大区间 `==`/`!=`、哈希、字典键、`len` OverflowError、正反向、不同止点相同序列用例。
- T5（implement）`docs/versions.rst` Unreleased 段补充变更说明。
- T6（ci_test）本地验证 + CI 五阶段（rule_review→unit_test→compile→deploy→functional_test），覆盖率 ≥ 99%。

依赖：T4 ← T1,T2,T3；T6 ← T1–T5；T1/T2/T3/T5 无依赖。

## 约束与交付阶段

- 仅改 `more_itertools/more.py`、`tests/test_more.py`、`docs/versions.rst`；其余文件禁止修改。
- 保留 `len()` OverflowError 语义；`==`/`!=`/哈希不得迭代区间。
- 覆盖率 ≥ 99%；测试框架 unittest；Python ≥ 3.11。
- CI：完整五阶段验证，覆盖率 ≥ 99%。
- AB：不生成（用户未要求实验）。CD：不生成（用户未要求发布）。

## 本地验证命令

```bash
python -m unittest tests.test_more.NumericRangeTests -v
python -m unittest
coverage run --include="more_itertools/*.py" -m unittest && coverage report --show-missing --fail-under=99
ruff check more_itertools tests && ruff format --check .
```

## 关键证据（已现场验证）

- 内置 `range`：`len(range(0, sys.maxsize+1, 1))` 抛 OverflowError；`hash(...)` 正常；`==` 为 True；可作字典键。
- 当前 `numeric_range`：超大区间 `==`/`!=`/`hash`/字典键均抛 OverflowError（`len()` 触发）；普通区间哈希已与内置 `range` 完全一致。
- `self._len` 为任意精度整数且缓存；用 `self._len` 替代 `len()` 后，`==`/`hash` 结果与内置 `range` 一致。
