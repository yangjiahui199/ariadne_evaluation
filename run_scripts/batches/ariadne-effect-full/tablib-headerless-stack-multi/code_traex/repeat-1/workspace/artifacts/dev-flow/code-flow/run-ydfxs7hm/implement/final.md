完成

本轮为 `dev_flow/implement`（REQ-6 复核累计交付，review-only）：

- **review**：逐项核对 `src/tablib/core.py:769` 的 `stack_cols` 实现与 REQ-1..REQ-3 一致（无 headers 按 `range(width)+get_col(index)` 数字位置拼接且不遍历 None；不同宽度先左后右、类型不变、不就地修改输入；有 headers 沿用 `self.headers + other.headers`；混合抛 `HeadersNeeded`、height 不等抛 `InvalidDimensions`、非 Dataset 抛 `TypeError`）。回归测试 7 个含 `stack` 用例覆盖四类回归、无 skip/xfail、未放松断言、未调用外部服务（REQ-4）。docstring 与 REQ-5 一致。无缺陷，未制造新功能或改动。
- **UT**：`PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack` → 退出码 0，`10 passed, 156 deselected in 0.27s`。
- 命令/退出码/结果已保存到 `artifacts/dev-flow/implementations/logs/`；`implementation.json`、`gate.json`、`changes.jsonl`、`input.json` 已更新；当前快照（source `d18b2761…`、test `c5309f69…`、review `2eefb704…`）复核与已记录一致。
- 固定结果已写入 `artifacts/dev-flow/implementations/result.json`：`{"conclusion": "succeeded"}`。