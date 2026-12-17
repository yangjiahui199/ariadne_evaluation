完成。

本轮为 `dev_flow/implement` 阶段执行结果：

**结论**：`succeeded`（已写入固定结果文件 `artifacts/dev-flow/implementations/result.json`）。

**做了什么**：
1. 读取上游需求计划（`requirement-plans/`，本轮 `plan_action=updated`，主体已推进为默认 C 加速路径），确认前置 `prepare`/`requirement-plans` 均 `succeeded`。
2. 核对源码：`simplejson/_speedups.c` 的 `encoder_encode_decimal`（`encoder_listencode_obj` 递归覆盖嵌套值 + `encoder_stringify_key` 覆盖键）与 `simplejson/encoder.py` 的 `decimalstr`/`_stringify_key` 已正确实现非有限 Decimal 遵循 `allow_nan`/`ignore_nan`（sNaN/-NaN 归一化为 NaN，有限值保留 `str`），且未禁用 C 编码器、未强制回退。
3. 针对本轮更新后 `acc-3/acc-4/acc-6` 明确要求的「嵌套于 list/dict 的值」在 `allow_nan=False`/`allow_nan=True` 下的覆盖，强化 `simplejson/tests/test_decimal.py`：嵌套值与键在 ignore/deny/allow 三模式补齐断言（新增 `NON_FINITE_TOKEN` 映射）。
4. 本地验证：
   - `python3 setup.py build_ext --inplace` → exit 0
   - 接线检查：`c_make_encoder`/`c_make_scanner` 均非 None（默认 C 路径生效）
   - `python3 -m unittest discover -s simplejson/tests`（C 路径）→ 225 tests OK (skipped=30)，exit 0
   - 纯 Python 路径（`_toggle_speedups(False)`）→ 225 tests OK (skipped=41)，exit 0
5. 构建产物（`build/`、`.so`）已清理未提交；`git status` 仅 4 个允许的业务文件改动。

**门禁**：`todos_implemented` / `diff_valid` / `scope_valid` / `snapshot_recorded` 均 `passed`。

**快照**（`dev_sim snapshot` 重算一致）：
- source: `6ef13eb64f83e08954ab090fec7a686c363b0f202bcf3956af1da5968d36298e`
- test: `5fc3ae33917570fb854df23bb8d5e570059cd014e9f694964346165ca08d7683`
- review: `8cd0c25b9d62cc4677dd07b219a5608cfdd3dc7821952eb0441210c3af81966a`

业务产物已更新至 `artifacts/dev-flow/implementations/`（`implementation.json`、`gate.json`、`source.json`、`changes.diff`、`changes.jsonl`、`logs/implement.log`、`input.json`）。`implementation_action=updated`，`invalidated_nodes=["ci_test"]`（test/review 快照变化，源码未变）。