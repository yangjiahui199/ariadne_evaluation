完成。

ci_test 阶段已核验通过并落盘。执行内容与本轮结论：

**前置核验**
- 需求计划（`requirement-plans/result.json`）、实现（`implementations/result.json`）、prepare 均 `succeeded`，有效计划含 R1–R4 / AC1–AC8，约束 C5 限定本轮只做 review + UT。
- 当前代码三组快照与实现记录一致，未变：source `aab8a5d4…`、test `139910f3…`、review `43aff29e…`。

**本轮重验（重新确认，非沿用旧标记）**
- 本地编译：`python3 setup.py build_ext --inplace` 退出码 0。
- 本地 review：review manifest 62 项 vs 基线，仅 4 个预期文件变更（`index.rst`、`simplejson/_speedups.c`、`simplejson/encoder.py`、`simplejson/tests/test_decimal.py`），无新增/删除；受保护路径（`setup.py`/`pyproject.toml`/`.github/`/`_speedups_scan.h`）未变，C 编码器未禁用、未强制回退，float 路径未改。
- UT：`python3 -m unittest discover -s simplejson/tests` 退出码 0，`Ran 226 tests OK (skipped=30)`。
- 双后端一致性（AC5）：C 默认路径与 `_toggle_speedups(False)` 纯 Python 路径对 NaN/sNaN/-sNaN/Infinity/-Infinity 的 allow_nan/ignore_nan/默认输出、嵌套值、键逐项一致；有限精度保留。
- 扩展可用性（AC8）：`c_make_encoder is make_encoder` 与 `c_make_scanner is make_scanner` 均为 True。
- 生成的 `.so` 与 `build/` 已清理，未提交。

**产物落盘**
- `artifacts/dev-flow/ci-tests/result.json` → `{"conclusion": "succeeded"}`
- 新尝试证据：`rule-review/attempts/0003/`、`unit-test/attempts/0003/`（build/test/wiring/dual-backend 日志）
- 更新 `ci.json`、`input.json`（当前任务）、`gate.json`，追加 `results.jsonl` 摘要。
- compile/deploy/functional_test 按任务约束 C5 标记 `not_run`（非失败）；ab/cd 本需求不要求。