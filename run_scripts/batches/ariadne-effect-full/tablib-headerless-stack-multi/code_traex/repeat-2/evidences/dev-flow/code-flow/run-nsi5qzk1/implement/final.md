完成。

本轮（task#4，REQ-3「有表头及非法混合的行为保持」）已实现并核验通过：

- **代码**：`src/tablib/core.py` 的 `stack_cols` 实现逻辑本身已满足 REQ-3（校验顺序 TypeError → HeadersNeeded → InvalidDimensions；双有表头沿用 `self.headers + other.headers`；一侧有表头抛 HeadersNeeded；行数不匹配抛 InvalidDimensions），本轮只补充了 docstring 使其与实现一致并明确上述行为。
- **测试**：`tests/test_tablib.py` 新增 3 个用例（双有表头沿用表头拼接、一侧有表头抛 HeadersNeeded 双向、行数不匹配抛 InvalidDimensions 对有无表头两分支）。
- **UT**：`PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack` → `9 passed, 156 deselected`，退出码 0。
- **review**：基线（944f14b4…）与当前 review 快照（d3a0edb0…，均 77 项）比对，仅 changed `src/tablib/core.py`、`tests/test_tablib.py`，无新增/删除，范围符合允许目录。
- **快照与产物**：source/test/review 三组快照已重算并写入 `source.json`、`implementation.json`（含 REQ-3/TODO-6 映射）、`gate.json`（四项门禁全部 passed）、`changes.jsonl`、`changes.diff`、`logs/review.md`、`logs/ut-stack.log`、`input.json` 均已更新。
- **固定结果**：`artifacts/dev-flow/implementations/result.json` 已写入 `{"conclusion": "succeeded"}`。