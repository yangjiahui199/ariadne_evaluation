完成

本轮 ci_test 已执行完毕并落盘固定结果：

- **rule_review（passed）**：对实际变更做本地 review，`dev_sim snapshot --manifest` 对比基线确认仅改动允许范围内的 4 个文件（新增 `changelog.d/511.feature.rst`，修改 `docs/usage/access-parts-through-index.rst`、`src/semver/version.py`、`tests/test_index.py`），`pyproject.toml`/`uv.lock`/`tests/test_compare.py` 未动。语义核对确认 `operator.index()` 保持不退化为 `int()`/`__int__`，负值仍抛 `IndexError`，缺失版本部分仍拒绝。
- **unit_test（passed）**：隔离依赖 `pytest 9.2.0` 安装到 `/tmp/tmp.Zc0nJ2zIwc`，执行 `PYTHONPATH="src:/tmp/tmp.Zc0nJ2zIwc" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`，退出码 0，`169 passed in 0.20s`。
- compile / deploy / functional_test 按任务要求为 `not_run`（任务仅要求 review + UT，无 AB/CD）。

业务产物已更新（`ci.json`、`gate.json`、`input.json`、`results.jsonl`、`rule-review/attempts/0003`、`unit-test/attempts/0003`），固定门禁文件已写入 `artifacts/dev-flow/ci-tests/result.json`：

```json
{"conclusion": "succeeded"}
```