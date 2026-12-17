完成。

implement 阶段已执行完毕并核验通过，固定结果文件已写入 `{"conclusion": "succeeded"}`。

本轮实际工作摘要：

- **前置确认**：prepare 成功（cli.snapshot_supported=true），requirement-plan 主计划 `plan.json` 门禁 passed（REQ-1 有效）。
- **代码实现**（`src/tablib/core.py` stack_cols）：当 `self.headers` 与 `other.headers` 均为 `None` 时，改为按数字列位置 `get_col(index)` 逐列拼接，结果不设置 headers（保持 `None`），不再遍历 `None`；混合 header 仍抛 `HeadersNeeded`、height 不等仍抛 `InvalidDimensions`、两者有 header 的原有行为不变。
- **测试**（`tests/test_tablib.py`）：新增 `test_headerless_stack_cols`、`test_stack_cols_rejects_mixed_headers`、`test_stack_cols_rejects_dimension_mismatch`。
- **公开说明**：更新 stack_cols docstring（由 docs/api.rst autodoc 呈现）。
- **本地 review**：`git diff` 仅涉及 `src/tablib/core.py` 与 `tests/test_tablib.py`，无越权/禁止文件改动；review manifest 与基线比对无新增/删除文件，仅两个允许文件内容变化。
- **UT**：隔离依赖（pytest-9.2.0 / xlrd / odfpy / openpyxl）下执行 `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack`，退出码 0，结果 `6 passed, 156 deselected in 0.26s`。

产物已落盘：`implementation.json`、`changes.diff`、`source.json`（source/test/review 快照）、`gate.json`（四项门禁全 passed）、`changes.jsonl`、`scope.json`/`baseline.json` 及日志。未执行模拟编译、部署、功能测试、AB 或 CD。