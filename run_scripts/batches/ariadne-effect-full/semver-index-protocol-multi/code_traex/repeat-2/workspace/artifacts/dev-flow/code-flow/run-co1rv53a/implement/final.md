完成。

本阶段（dev_flow/implement）已执行完毕并核验通过：

- **回归已落地**：`tests/test_index.py` 已覆盖三类回归——自定义索引（`_Index`/`__index__` 直接下标）、切片（`__index__` 起止，含缺省/单元素/负边界）、仅实现 `__int__` 的错误输入（`_IntOnly` 直接下标与切片起止均抛 `TypeError`），均无 skip/xfail、未过滤、未放松断言、未使用外部服务。`src/semver/version.py` 的 `__getitem__` 用 `operator.index` 实现，代码已满足需求，无需新增代码（`implementation_action=reused`）。
- **本地 review**：`git diff` 仅 `src/semver/version.py` 与 `tests/test_index.py`，无冲突/占位/越界，无新增第三方依赖，负索引限制保持。
- **隔离 UT**：`test_deps=/tmp/tmp.XlViVQ10CN`（pip 安装 pytest 9.2.0）；命令 `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py` → **167 passed，退出码 0**，命令/退出码/结果已存 `artifacts/dev-flow/implementations/logs/ut.log`。
- **快照重算**：source/test/review 三组 ID 与记录一致（`57faf3bb…`/`9aacdb08…`/`6c86c88a…`），确认无代码变更。
- **门禁**：四项实现门禁（todos_implemented/diff_valid/scope_valid/snapshot_recorded）全部 passed，产物已更新（implementation.json、gate.json、source.json、changes.jsonl、logs）。
- **固定结果**：已写入 `artifacts/dev-flow/implementations/result.json` → `{"conclusion": "succeeded"}`。