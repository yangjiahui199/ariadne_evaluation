完成

本轮执行了 dev_flow/requirement_plan 的「复核累计交付」：

- **逐项 review（无缺陷，未制造新功能/改动）**
  - `src/semver/version.py` 的 `__getitem__` 用 `operator.index()` 归一化单元素索引与 slice 起点/终点（非 None），保留 step 与缺省起止，负值抛 `IndexError("Version index cannot be negative")`，越界抛 `IndexError("Version part undefined")`，仅有 `__int__` 的对象及 str/float/None 抛 `TypeError`，未退化为 `int()` 转换 —— 与说明一致。
  - `tests/test_index.py` 覆盖 `__index__` 单元素/slice 边界及 TypeError 边界，无 skip/xfail、无外部服务、断言未放松 —— 与实现/文档一致。
  - `__getitem__` docstring、`docs/usage/access-parts-through-index.rst`、`changelog.d/511.feature.rst` 说明相互一致。
- **本地 review + 隔离 UT**：`PYTHONPATH="src:/tmp/tmp.feRSVSeJl9" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`，退出码 `0`，`169 passed in 0.21s`。命令、退出码、结果已保存到 `artifacts/dev-flow/requirement-plans/logs/review-verify.log`。
- **业务产物已更新**：`input.json`（当前 task）、`plan.json`（新增 REQ-12 与 AC-22~AC-25、TODO-4 扩展为复核+验证、invalidated_nodes 置空）、`plan.md`、`gate.json`（五项门禁全部通过）、`changes.jsonl`、`source-files.json`。
- **固定结果已写入** `artifacts/dev-flow/requirement-plans/result.json`：`{"conclusion": "succeeded", "ab_required": false, "cd_required": false}`（本任务明确只 review 和 UT，不执行 AB/CD）。