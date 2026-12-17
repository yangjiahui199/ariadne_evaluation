完成。

本轮为补充验收信息（`__int__` ≠ `__index__`，两种接口不得混淆），已确认收到并核验：当前实现 `src/semver/version.py` 的 `__getitem__` 已使用 `operator.index`（仅认 `__index__` 协议），`tests/test_index.py` 已含 `_IntOnly`（仅 `__int__`）/float/str 抛 `TypeError` 的用例，与该验收信息一致，无需改代码或执行平台任务。

已更新业务产物（`input.json`、`ci.json`、`logs/ci-test.log`、`results.jsonl`），并按门禁写入固定结果文件 `artifacts/dev-flow/ci-tests/result.json`：

```json
{"conclusion": "succeeded"}
```