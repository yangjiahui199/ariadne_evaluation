完成

本轮为 implement 节点。核验结论：

- **前置**：`prepare` 已成功（`cli.snapshot_supported=true`），`requirement-plans` 已成功（`ab_required=true`、`cd_required=true`）。
- **本轮任务范围**：REQ-7/8/9 对应 `TODO-CI-1`(ci)、`TODO-AB-1`(ab)、`TODO-CD-1`(cd)，属后续 ci_test/ab_validate/cd_release 节点，不在实现节点标记。
- **实现复用核验**：REQ-1..REQ-6 的实现 TODO 仍有真实代码依据（`src/tablib/core.py` 的 `stack_cols` 无表头按数字位置拼接、有表头沿用表头拼接、保留校验分支、docstring 更新；`tests/test_tablib.py` 7 个含 `stack` 的回归用例覆盖四类回归）。
- **快照**：按 `worktree/scope.json` 重算 source/test/review 快照与已记录一致（`d18b2761…`/`c5309f69…`/`2eefb704…`），代码未改动；manifest 比对仅 `core.py` 与 `test_tablib.py` 相对基线变化，无新增/删除文件。
- **门禁**：四项（todos_implemented / diff_valid / scope_valid / snapshot_recorded）全部 passed。

已落盘 `artifacts/dev-flow/implementations/`（input.json、implementation.json、source.json、gate.json、changes.jsonl）并写入固定结果 `result.json`：`{"conclusion": "succeeded"}`。