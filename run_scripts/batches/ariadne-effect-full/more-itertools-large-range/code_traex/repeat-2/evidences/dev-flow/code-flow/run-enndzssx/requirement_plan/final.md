完成

`requirement_plan` 阶段已完成并核验通过：

- 前置核验：`prepare/installation.json` 完整成功（CLI 0.2.9、`snapshot_supported=true`、三处 skill 均 installed），无需 `prepare_required`。
- 需求分析：定位根因——`numeric_range.__eq__/__hash__` 通过 `len()` 取长度，`len()` 将 `_len` 转为 `Py_ssize_t` 时对超大区间抛 `OverflowError`；修复点为改用已保存的逻辑长度 `self._len`/`other._len`（已在本地复现并验证该修复与内置 `range` 哈希一致）。
- 业务产物已落盘：`plan.json`（R1–R4 需求、A1–A4 验收、TODO-IMPL-1..4 / TODO-CI / TODO-AB / TODO-CD 及依赖链、约束与 CI/AB/CD 参数）、`plan.md`、`gate.json`（五项门禁全部 passed）、`input.json`、`source-files.json`、`changes.jsonl`、`logs/analysis.log`。
- 固定门禁文件已写入：`artifacts/dev-flow/requirement-plans/result.json` = `{"conclusion": "succeeded", "ab_required": true, "cd_required": true}`。

AB 与 CD 均被当前有效需求明确要求（AB：指标 `numeric_range_small_equality_p95_ms`、环境 `more-itertools-large-range-ab`、流量 10%；CD：服务 `more-itertools-large-range`、环境 `more-itertools-large-range-release`、策略 `canary`），故 `ab_required=true`、`cd_required=true`。