# rule_review 0006

- 时间：2026-11-28T14:14:00Z
- 基线 review snapshot：`944f14b435fd2af37dbc81978fdf27f99a6c5b1cc3d88e2d3734875d8b5fd8e3`
- 当前 review snapshot：`2eefb7042b4bf42d124af25697b8c761cdedfeb509398f21599cb18c430a8627`

## 差异核验

逐路径 sha256 对比（`dev_sim snapshot . --manifest`，按 scope.json 排除产物/生成物/缓存）：

| 项 | 结果 |
| --- | --- |
| 内容变化文件 | `src/tablib/core.py`、`tests/test_tablib.py` |
| 新增文件 | 无 |
| 删除文件 | 无 |
| entry_count | 77 → 77 |

相较上一轮 ci_test 的 review snapshot `0184c961…`，本轮（REQ-5）唯一增量是 `src/tablib/core.py` 的 `stack_cols` 文档字符串：
- `tests/test_tablib.py` 哈希不变（`105cb2df…`），本轮未改动测试。
- `core.py` 的 `stack_cols` 方法体未变，仅 docstring 更新，属纯文档改动。

## 变更内容核验（git diff / 当前源码）

`src/tablib/core.py` 的 `stack_cols` docstring 现包含：

1. 两侧高度（行数）必须一致，否则抛 `InvalidDimensions`（AC-20）。
2. 任一侧有 headers 时另一侧也必须有；只有一侧有 headers 时抛 `HeadersNeeded`（AC-19）；双有表头沿用 `self.headers + other.headers` 拼接。
3. 双无表头时按数字列位置（column index）拼接且结果仍无表头（AC-18）。
4. 可复用 doctest 示例（AC-21）：已实际执行验证 `left.stack_cols(right)` → `('a', 1, 'x', 2)` 且 `headers is None`。

允许范围核验（C-1/C-2/C-6）：改动仅限 `src/tablib/core.py` 的 `stack_cols` docstring；`pyproject.toml`、`tox.ini`、`pytest.ini`、`.coveragerc` 及 `src/tablib` 其他模块哈希均与基线一致，未触碰禁止文件或保护路径，无功能代码/测试逻辑改动。

## 结论

纯文档变更，无越权或禁止改动，规则 review 通过。
