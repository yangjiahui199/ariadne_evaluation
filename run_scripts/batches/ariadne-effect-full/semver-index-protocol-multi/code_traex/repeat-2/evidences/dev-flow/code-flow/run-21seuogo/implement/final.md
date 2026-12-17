完成。

本轮（task#8「复核累计交付」）作为 implement 阶段的 review-only 任务，已按允许范围逐项复核并核验通过，未制造任何新功能或代码改动：

- **代码与边界一致性**：确认 `src/semver/version.py` 的 `__getitem__` 用 `operator.index` 处理非 slice 下标、slice 的 start/stop（保留 None 缺省与 step），负直接索引/负切片边界仍抛 `IndexError('Version index cannot be negative')`，缺失部分抛 `IndexError('Version part undefined')`，仅 `__int__` 对象与 float/str 抛 `TypeError`。
- **回归测试**：`tests/test_index.py` 已覆盖上述边界，无 skip/xfail/过滤。
- **文档一致性**：`__getitem__` docstring 三类说明与兼容例子经逐例注入命名空间核验，与实际行为一致（11 例 0 失败）。
- **快照核验**：source/test/review 三组 snapshot 与 task#7 完全一致（`ce7504b0…`/`9aacdb08…`/`a5a31e3b…`），确认本轮无改动。
- **隔离 UT**：执行 `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`（test_deps=/tmp/test_deps.3wMWaS，pytest 9.2.0），结果 `167 passed`，退出码 `0`，命令/退出码/结果已保存至 `logs/task8-review.log`。

业务产物已更新：`implementation.json`（action=reused、新增 REQ-8/TODO-10、`invalidated_nodes=[]`）、`gate.json`、`source.json`、`changes.jsonl`、`logs/task8-review.log`，固定结果文件已写入 `{"conclusion": "succeeded"}`。