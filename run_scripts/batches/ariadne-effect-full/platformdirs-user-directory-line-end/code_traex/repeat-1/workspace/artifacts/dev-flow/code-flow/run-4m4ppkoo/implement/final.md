完成。

implement 阶段已完成并核验通过：

- **修复**：`src/platformdirs/unix.py` 中 `_get_user_dirs_folder` 现在把 `terminated=line.endswith("\n")` 传给 `_resolve_user_dirs_value`；后者仅对无引号值在行被 LF/CRLF 终止时丢弃孤立的尾部反斜杠，并保留 `\\` 转义反斜杠与反斜杠直接到文件末尾（无换行）的字面处理。
- **回归测试**：`tests/test_unix.py` 增补 CRLF / 绝对路径 / 不跨记录拼接用例。
- **本地验证**（全部退出码 0）：`tests/test_unix.py` 874 passed；`compileall src/platformdirs` OK；`tests/test_unix.py tests/test_api.py` 1278 passed, 11 skipped。
- **快照与产物**：source/test/review 快照、`scope.json`、`baseline.json`（自 HEAD 原始态重算，排除 `__pycache__`/生成 `version.py`）、`implementation.json`、`source.json`、`changes.diff`、`gate.json`、`changes.jsonl`、日志均已落盘。
- **固定门禁结果**已写入 `artifacts/dev-flow/implementations/result.json`：`{"conclusion": "succeeded"}`。

CI/AB/CD 属于后续节点（TODO-ci/ab/cd 保持 pending），本节点未执行。