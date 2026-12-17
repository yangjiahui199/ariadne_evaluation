完成。

已执行 dev_flow/ci_test 阶段并按本轮 task（保留有限 Decimal 精度及旧接口）完成核验：

- **前置确认**：prepare / requirement-plans / implement 三个上游 `result.json` 均为 `succeeded`。
- **rule_review**（attempts/0004）：`dev_sim snapshot --manifest` 与 baseline `4d32cb19…` 逐文件比对，仅 4 个允许文件变更（`index.rst`、`simplejson/_speedups.c` Decimal 分支、`simplejson/encoder.py`、`simplejson/tests/test_decimal.py`），无新增/删除文件、无依赖变更、无 C 编码器禁用、无强制回退、float 路径零改动 → passed。
- **本地构建 + UT**（attempts/0004）：
  - `python3 setup.py build_ext --inplace` 退出码 0（gcc 12.2.0）。
  - wiring 检查 `c_make_encoder is make_encoder`、`c_make_scanner is make_scanner` 均通过，默认 C 路径真实生效。
  - `python3 -m unittest discover -s simplejson/tests` C 路径：225 tests OK (skipped=30)，退出码 0。
  - `_toggle_speedups(False)` 纯 Python 路径：225 tests OK (skipped=41)，退出码 0。
  - `simplejson.tests.test_float`：6 tests OK（普通 float 无漂移）。
  - 两种编码器分别验证的 acceptance sanity：有限 Decimal 精度 + 尾零格式（== str(d)）、非有限 Decimal 嵌套值/键三模式、sNaN/-NaN 归一化、float 语义不变 → 全部 OK。
- **构建产物清理**：build 目录与 `.so` 已清理未提交，`git status` 仅剩 4 个允许修改文件。
- **门禁与产物**：`ci.json`、`gate.json`（rule_review/unit_test passed，compile/deploy/functional_test/artifact_alignment 依 task 明确排除标记 not_run）、`input.json`、`results.jsonl` 已更新，三组快照（source/test/review）与实现记录一致。
- **固定结果**：`artifacts/dev-flow/ci-tests/result.json` 已写入 `{"conclusion": "succeeded"}`。