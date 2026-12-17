完成。

implement 阶段已完成并核验通过，固定结果文件已写入 `succeeded`。

**实现内容**
- `src/platformdirs/unix.py`：`_get_user_dirs_folder` 将 `line_continuation=line.endswith("\n")` 传给 `_resolve_user_dirs_value`；后者仅对无引号（bare）值，在行尾反斜杠后紧跟 LF/CRLF 时去掉该续行反斜杠，EOF 字面反斜杠（正则 `\\Z` 路径）保持不变，不动引号值与跨记录逻辑。
- `tests/test_unix.py`：在 `test_user_dirs_read_like_xdg_user_dir` 增补 5 个用例（绝对路径 LF/CRLF/EOF、`$HOME/` CRLF、以及「不吞下一项配置」），沿用临时 HOME/XDG_CONFIG_HOME 的 `user_dirs_file` fixture。

**本地验证（全部通过）**
- `pytest tests/test_unix.py` → 875 passed
- `python3 -m compileall -q src/platformdirs` → OK
- `pytest tests/test_unix.py tests/test_api.py` → 1279 passed, 11 skipped
- 定向反斜杠用例 → 7 passed

**产物**
- `artifacts/dev-flow/implementations/result.json` → `{"conclusion": "succeeded"}`
- 同步落盘 `implementation.json`、`source.json`、`gate.json`、`changes.diff`、`changes.jsonl`、`input.json`、`logs/`
- `artifacts/dev-flow/worktree/` 下保存了 `scope.json` 与 review 基线 `baseline.json`（review manifest 比对仅 `unix.py` 与 `test_unix.py` 两文件变化，无新增/删除）

CI/AB/CD（TODO-4/5/6）未在本节点执行，已作为下游节点记录为 pending 并将 `ci_test/ab_validate/cd_release` 标记为失效待重验。