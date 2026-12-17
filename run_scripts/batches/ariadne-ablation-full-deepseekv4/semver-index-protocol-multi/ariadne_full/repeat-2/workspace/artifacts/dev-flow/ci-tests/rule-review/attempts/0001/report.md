# 本地 review：Version 下标支持标准索引协议（__index__）

- plan_id：`semver-index-protocol-multi`
- review 范围：`.`（工作区根），对照实现阶段基线 `artifacts/dev-flow/worktree/baseline.json` 与实现快照
- 结论：**passed**（范围合规、依赖未改、负索引限制与 int/slice 行为未回归）

## 1. 变更范围核验

`git status --porcelain` + `git diff` 与实现阶段 `scope-check.md` 一致，实际变更仅：

| 状态 | 文件 | 是否允许 |
| --- | --- | --- |
| modified | `src/semver/version.py` | 是（C-1 生产实现唯一允许文件） |
| modified | `tests/test_index.py` | 是（C-2 测试唯一允许文件） |
| added (untracked) | `changelog.d/503.bugfix.rst` | 是（C-3 changelog bugfix newsfragment） |

受保护文件核验：`pyproject.toml`、`uv.lock`、`setup.cfg`、`tox.ini`、`.pytest.ini`、`MANIFEST.in`、`src/semver/` 其他文件、`tests/` 其他文件均**未改动**。依赖与构建配置未改（AC-7.2）。

当前工作区 `src/semver/version.py`、`tests/test_index.py` 内容与实现阶段记录的 changes.diff 一致（仅差异为 changelog 未跟踪文件未进入 `git diff`，其内容与 changes.diff 记录一致），实现阶段 source/test/review 快照仍有效。

## 2. 代码行为 review（src/semver/version.py:616-652）

改动：`__getitem__` 下标类型 `Union[int, slice]` → `Union[SupportsIndex, slice]`；非 slice 下标先 `operator.index()` 规范化为 int，再构造 `slice(index, index+1)`；负 start/stop 检查逻辑保留。

- **int 下标**：`operator.index(int)` 返回自身 → `slice(i, i+1)`，与基线完全一致（AC-1.3）。
- **slice 下标**：`isinstance(index, slice)` 分支跳过规范化，直接进入负索引检查，与基线一致（AC-1.3）。
- **`__index__` 对象**：`operator.index(obj)` 返回 `obj.__index__()` 的 int → `slice(i, i+1)`，返回与同整数下标一致的值（AC-1.1、AC-1.2）。
- **负整数 / 负 `__index__` / 负 slice**：规范化后构造负 slice 或直接负 slice，`index.start < 0` 或 `index.stop < 0` → 抛 `IndexError("Version index cannot be negative")`（AC-2.1、AC-2.2、AC-2.3）。
- **非 int/slice/`__index__` 对象（如 float）**：`operator.index()` 抛 `TypeError`（AC-1.4）。基线对此类输入会在负索引检查处访问 `.stop/.start` 抛 `AttributeError`，本次统一为更规范的 `TypeError`，属下标处理的直接相关修正，非不相关行为回归。

## 3. 依赖与不相关行为

- 依赖/构建配置未改（见第 1 节）。
- `tests/test_compare.py` 未改，作为回归只读；`tests/test_index.py` 既有用例未删除/弱化（AC-3.4）。

## 4. 结论

改动仅落在允许范围，依赖与不相关行为未改，负索引限制保持，int/slice 行为未回归。`rule_review = passed`。
