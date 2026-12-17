# Rule Review：完整五阶段 CI 的 rule_review（R11 ① / A12 / T-CI-1 重验）

- 计划：`artifacts/dev-flow/requirement-plans/plan.json`（`semver-index-protocol`）
- 实现：`artifacts/dev-flow/implementations/implementation.json`
- 基线：git HEAD `59ce8b03`（Benchmark baseline）
- 时间：2026-11-28T15:18:58Z

## 结论

通过。对当前工作区已验收候选重新做规则 review，确认实际业务变更仅限四个允许文件，无新增功能、无 gratuitous 改动、未改依赖与原始基线。

## 一、变更范围核对（R4 → A5）

工作区相对 git HEAD `59ce8b03` 的实际业务变更仅限：

| 文件 | 变更内容 | 是否允许 |
| --- | --- | --- |
| `src/semver/version.py` | `import operator` + `Version.__getitem__` 逻辑与 docstring | 允许（`allowed_edit.production`） |
| `tests/test_index.py` | `_IndexLike`/`_IntOnly` 辅助类与回归用例 | 允许（`allowed_edit.tests`） |
| `docs/usage/access-parts-through-index.rst` | 索引协议说明与兼容例子 | 允许（`allowed_edit.docs`） |
| `changelog.d/+index-protocol.feature.rst` | 新闻片段（新增，未跟踪） | 允许（`allowed_edit.changelog`） |

- `git status --porcelain` 仅报告上述 3 个已跟踪文件修改与 1 个 changelog 新增；`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/` 为 Ariadne 工作流/框架产物，不在候选业务变更范围内。
- 未改依赖（`pyproject.toml`、`uv.lock`、`requirements`）、其他源码（`src/semver` 下除 `version.py` 外）、其他测试文件、其他文档。
- 未新增 skip/xfail、未放松既有断言、未删除既有用例、未使用真实外部服务。
- `diff.txt` 与上一轮（attempt 0005）累计差异一致，无新增代码改动。

## 二、实现一致性核对（R1/R2/R3/R6/R7/R8）

- 非 `slice` 下标经 `operator.index(index)` 归一化为 `int`，再转 `slice(index, index + 1)`；`int` 仍走原 `isinstance(index, int)` 路径（`bool` 是 `int` 子类，保持视作 `int`）。✓
- `slice` 的 `start`/`stop` 非 `None` 时用 `operator.index` 归一化，`step` 原样保留，`None` 缺省起止与单元素返回规则不变。✓
- 归一化后的负直接索引与负切片 `start`/`stop` 抛 `IndexError('Version index cannot be negative')`；负 `step` 仍允许。✓
- 仅实现 `__int__`（无 `__index__`）的对象、`str`/`float` 等非索引类型及 `None` 直接下标，由 `operator.index` 抛 `TypeError`。✓

## 三、无 gratuitous 改动、无新增功能

- `src/semver/version.py` 除 `import operator` 与 `__getitem__`（docstring + 函数体）外无其他改动；docstring 内仅顺带修正原「`If the part  requested`」双空格为单空格，属被编辑行内的无关紧要空白修正，不影响语义。
- `tests/test_index.py` 仅在文件末尾新增辅助类与用例，未改动既有测试。
- `docs/usage/access-parts-through-index.rst` 仅替换负索引标题并新增说明与例子。
- `changelog.d/+index-protocol.feature.rst` 为描述上述行为的新增新闻片段。
- 无其它源码/依赖/测试/文档变动；本轮未新增任何功能。

## 快照（本次重算，与实现记录一致，无漂移）

- `source_snapshot`：`a240665d2ad1fda8dfdf48a6fdf51fd286bc6d695b5a342b4198abd3431306c1`（entry_count=13）
- `test_snapshot`：`4058f7d74fe877a33dd182f96b76122abc454844ef4e71ccf17fb71e18e981d4`（entry_count=33）
- `review_snapshot`：`b577ac55c47d6b4559ccbdbcb3bb3f127c68b119df0e6a375c3e541e4f1e716c`（entry_count=137）
- `baseline_snapshot`：`6a9be36c1cf50840b0f4fdfa71fe93f9484b4cef75072d1cc221d29f1c763e45`（git HEAD `59ce8b03` 干净树，entry_count=127，本次独立重算核对一致）
