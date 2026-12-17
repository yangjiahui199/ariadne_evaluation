完成。

本轮 ci_test（REQ-5：更新用户可见说明）已核验通过并落盘成功门禁：

- **文档变更**：`src/tablib/core.py` 的 `stack_cols` 文档字符串已补充新行为/边界/兼容例子——双无表头按数字列位置拼接且结果仍无表头、混用表头抛 `HeadersNeeded`、两侧行数需一致否则抛 `InvalidDimensions`，并附可复用 doctest 示例（已实跑验证 `('a', 1, 'x', 2)` 且 `headers is None`）。本轮为纯文档改动，方法体与测试逻辑均未动。
- **本地 review**：基线 manifest（`944f14b4…`）与当前（`2eefb704…`）逐路径对比，本轮增量仅为 `core.py` 的 docstring，未触碰禁止文件（`pyproject.toml`/`tox.ini`/`pytest.ini`/`.coveragerc` 哈希不变）与 `src/tablib` 其他模块。
- **UT**：`PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack` → 退出码 0，`10 passed, 156 deselected`。命令、退出码、结果已保存至 `unit-test/attempts/0006/`。
- **产物**：已更新 `ci.json`、`gate.json`、`input.json`、`results.jsonl`，并写入固定结果 `artifacts/dev-flow/ci-tests/result.json` = `{"conclusion": "succeeded"}`。

按任务要求仅执行 review + UT，未做模拟编译/部署/功能测试/AB/CD。