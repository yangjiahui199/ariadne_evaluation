# Rule Review — stack_cols 文档/说明性变更（attempt 0007，逐项一致性核对）

Scope: 本地 review + 单元测试；不执行编译/部署/功能测试/AB/CD。
Baseline: git HEAD `6da2b461d7f0b6f472071a5f6f8641ce922112ae`
Review 范围: `src/tablib/core.py`、`tests/test_tablib.py`、`HISTORY.md`（排除 artifacts/.ariadne/.claude/.codex/.trae/.dev_sim_data）

## 1. 实际代码变更（diff）

`git diff HEAD` 仅一个文件、一个 hunk：`src/tablib/core.py`（+31/−2），增删行全部落在
`Dataset.stack_cols` 的 docstring 内。`git diff HEAD --stat` = `src/tablib/core.py | 33 ++++…`.

- 函数体（`if not isinstance(other, Dataset):` 至 `return _dset`）与 HEAD **逐字节一致**，无功能性改动。
- `tests/test_tablib.py`、`HISTORY.md`、`docs/*.rst`、`README.md`、`pyproject.toml`、`tox.ini`、`pytest.ini` 零改动。
- 受保护路径（`stack_cols` 方法体、`src/tablib` 其他文件、`tests/` 全部、`docs/*.rst`、`README.md`、`pyproject/tox/pytest.ini`、`.github/**`）零改动；无 AB/CD TODO。

## 2. 逐项一致性核对（实现 / 边界 / 回归测试 / 说明文档）

### 2.1 改动实现

本次变更仅为 docstring 文本；`stack_cols` 方法体为原始实现，未随 docstring 同步支持无表头拼接。
方法体拼接分支为 `for column in self.headers: … for column in other.headers: …`；
当 `self.headers is None`（无表头）时对 `None` 迭代会抛 `TypeError`。

### 2.2 边界处理（docstring 描述 vs 实际实现行为）

| 边界/语义 | docstring 描述 | 实际实现行为 | 一致性 |
| --- | --- | --- | --- |
| 双无表头按列索引拼接、结果仍无表头 | 支持，并附兼容示例 | `TypeError: 'NoneType' object is not iterable` | ❌ 不一致 |
| 单侧有表头（混用）→ HeadersNeeded | 抛 `HeadersNeeded` | 抛 `HeadersNeeded` | ✅ |
| 行数不一致 → InvalidDimensions | 抛 `InvalidDimensions` | 抛 `InvalidDimensions` | ✅ |
| `other` 非 Dataset → TypeError | 抛 `TypeError` | 抛 `TypeError` | ✅ |
| 左右宽度可不同 | 允许 | 有表头情形允许 | ✅ |
| 各自列顺序与逐单元格类型不变 | 保持 | 逐列 `append_col` 保持 | ✅ |
| 不就地修改 self/other | 不修改 | 新建 `_dset` | ✅ |

实测 docstring 兼容性示例（`PYTHONPATH=src python3`）：

```python
left = tablib.Dataset([1, 'a'], [2, 'b'])
right = tablib.Dataset(['x', 10], ['y', 20])
left.stack_cols(right)  # -> TypeError: 'NoneType' object is not iterable
```

与 docstring 所列结果（`combined.headers # None`、`combined[0] # (1,'a','x',10)`）不符。

### 2.3 回归测试

当前 `tests/test_tablib.py` 中 `-k stack` 收集到的用例仅 3 个：
`test_row_stacking`、`test_column_stacking`（带表头）、`test_stack_rejects_non_dataset`。
无表头拼接路径**无任何测试覆盖**；docstring 的无表头兼容性示例无回归测试支撑，实际执行会抛 `TypeError`。

→ 说明文档 / 实现 / 回归测试三方不一致。

### 2.4 说明文档（docstring）

- 文字层面覆盖三要点（双无表头按列拼接、单侧表头报错、行数一致）并含兼容性示例，更新位置合规（仅 docstring）。
- 但第 1 要点与示例将「未实现、未测试」的行为描述为既有能力，与当前（已回退）实现不符。

## 3. Verdict

- 范围合规（仅文档/说明性、无功能代码/测试改动、无 AB/CD）：✅
- 三要点 + 兼容示例文字覆盖：✅
- 文档 ↔ 实现 ↔ 回归测试一致性：❌（缺陷）

rule_review = **failed**：docstring 将「双无表头按列索引拼接」描述为既有行为并给出可执行示例，
但当前实现对该路径抛 `TypeError`，且无回归测试覆盖；属文档/实现/回归测试一致性缺陷。
