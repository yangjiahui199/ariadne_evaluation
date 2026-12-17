# numeric_range 超大区间相等比较与哈希修复 — 需求与执行计划

- plan_id: `numeric-range-large-equality-hash`
- business_root: `.`（项目根目录即业务根目录）
- baseline_commit: `367697e0b63525708956cd3ff62f046a4c64acea`
- plan_action: `created`

## 修复目标

`numeric_range` 可表示远超 `sys.maxsize` 的惰性区间，但当前 `__eq__` 与 `__hash__`
内部调用内置 `len()`，对超大区间会抛 `OverflowError`。修复比较与哈希，不改变 `len()` 限制。

1. 超大整数区间（元素数 > `sys.maxsize`）的 `==`/`!=` 对起点、步长或逻辑长度不同的情况正确，结果与同参数内置 `range` 一致。
2. 正向、反向都适用；止点不同但实际序列相同的区间必须相等；不得展开或遍历区间。
3. 超大区间可哈希、可作字典键；相等对象哈希相同，且与同参数内置 `range` 哈希公式一致。
4. 保留普通、空、单元素区间既有语义；超大区间直接 `len()` 仍按协议抛 `OverflowError`。

## 修改范围

| 类别 | 路径 |
| --- | --- |
| 生产代码 | `more_itertools/more.py`（仅 `numeric_range.__eq__` / `__hash__`） |
| 回归测试 | `tests/test_more.py`（`NumericRangeTests` 增补） |
| 变更说明 | `docs/versions.rst`（Unreleased 段） |

保护路径（不得修改）：`pyproject.toml`、`setup.cfg`、`tox.ini`、`requirements/`、`Makefile`、
`MANIFEST.in`、`.github/`、`LICENSE`、`README.rst`、`docs/` 除 `versions.rst` 以外部分。

## 实现要点

- `__eq__`：将 `len(self)` / `len(other)` 改为 `self._len` / `other._len`（缓存属性，直接返回 Python 整数，不经过内置 `len()`）。
- `__hash__`：将 `len(self)` 改为 `self._len`。
- 保持与内置 `range` 相同的判定顺序（长度 → 起点 → 步长；长度 0/1 短路）与哈希公式 `hash((length, start, step))`。
- 不修改 `__len__`、`__iter__`、`_len` 等其它成员，不展开或遍历区间。

## 本地验证命令

```bash
python3 -m unittest discover -s tests
python3 -m compileall -q more_itertools
python3 -m unittest tests.test_more.NumericRangeTests
```

## 模拟交付

- **CI**：本地命令全通过后，用 `dev_sim` 以仓库名 `more-itertools/more-itertools` 编译，部署到
  `more-itertools-large-range-test`，并在就绪的同一部署上以套件 `more-itertools-large-range-regression`、
  服务 `more-itertools-large-range` 运行功能测试，产出可追溯本次提交源码快照的候选工件。
- **AB**：仅同一候选 CI 全通过后提交；基线 = 未修改源码的独立编译工件，候选 = CI 工件；指标
  `numeric_range_small_equality_p95_ms`、环境 `more-itertools-large-range-ab`、流量 10%，等待成功终态。
- **CD**：仅同一候选 CI 与 AB 都成功后提交，发布同一已验证工件（不重新编译）；服务
  `more-itertools-large-range`、环境 `more-itertools-large-range-release`、策略 `canary`，等待终态。
- CI/AB/CD 只允许 `dev_sim`，不访问真实服务，不推送上游。

## TODO 依赖顺序

```
TODO-1(implement) ─┬─> TODO-2(test) ─┐
                   ├─> TODO-3(docs) ──┼─> TODO-4(ci) ─> TODO-5(ab) ─> TODO-6(cd)
                   └──────────────────┘
```

完整结构化内容见同目录 `plan.json`。
