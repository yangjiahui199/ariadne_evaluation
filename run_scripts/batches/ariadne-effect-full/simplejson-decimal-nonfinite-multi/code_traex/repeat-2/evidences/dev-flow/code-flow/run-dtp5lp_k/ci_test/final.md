已完成本轮 ci_test。

补充验收信息已收到并确认：`Decimal("0.00")` 和带多位有效数字的 Decimal 都是有限数，不能为统一非有限值处理而先转成 float。该信息已由上游 requirement_plan 落库为 acc-9，本轮无需修改代码、也无需执行平台任务。

本轮核验与落盘情况：

- **快照复核**：`dev_sim snapshot` 重算 source/test/review 三个快照，与既有成功记录逐 ID 一致（`6ef13eb64…` / `5fc3ae33…` / `8cd0c25b…`），确认本轮无代码/测试变更。
- **代码核验**：`encoder.py` 的 `decimalstr` 有限分支直接 `return str(o)`；`_speedups.c` 的 `encoder_encode_decimal` 有限分支直接 `return PyObject_Str(obj)`，两后端均无 `float(d)` / `PyFloat_From*` 调用，满足 acc-9。
- **本地 sanity 复核**：构建 C 扩展（exit 0）后分别在 C 路径与纯 Python 路径验证 `dumps(Decimal("0.00")) == "0.00"`、`"10.00"` 尾零与高精度值完整保留，均通过；验证后已清理 `.so` 与 `build/`。
- **业务产物**：更新 `ci.json`（ci_action=reused，含确认记录）、`gate.json`、`input.json`，追加 `results.jsonl`，并保存证据日志 `logs/acc9-confirm.log`。

固定最小结果已写入 `artifacts/dev-flow/ci-tests/result.json`：`{"conclusion": "succeeded"}`。