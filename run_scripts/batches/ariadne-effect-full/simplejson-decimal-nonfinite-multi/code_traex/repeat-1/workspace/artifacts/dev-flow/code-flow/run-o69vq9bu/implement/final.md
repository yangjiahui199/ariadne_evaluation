完成。

本阶段（dev_flow/implement）已执行并核验通过：

- **前置**：prepare `succeeded`、requirement-plans `succeeded`（R1–R4 / AC1–AC8 / T1–T4）。
- **代码**：既有实现已覆盖本轮 task（C 编码器与纯 Python 规则一致，含嵌套值与 sNaN），直接修改 `simplejson/_speedups.c` 的 Decimal 分支（`encoder_encode_decimal` 接入 `encoder_stringify_key` 与 `encoder_listencode_obj`），未禁用/绕过 C 编码器。本轮无新增代码差异。
- **核验**：
  - `python3 setup.py build_ext --inplace` → exit 0
  - wiring 检查（R4/AC8）：`c_make_encoder is make_encoder` 且 `c_make_scanner is make_scanner` → True
  - `python3 -m unittest discover -s simplejson/tests` → exit 0，`Ran 226 tests OK (skipped=30)`
  - 双后端（C 默认 / 纯 Python）对 NaN/sNaN/-sNaN/±Infinity 的 allow_nan/ignore_nan/默认输出逐项一致
- **快照**：清理构建产物后重算，source/test/review 三个 snapshot_id 与既有记录一致（代码未变）。
- **产物**：`implementation.json`（补 R4/AC8 映射）、`gate.json`（四项 passed）、`source.json`、`changes.jsonl`、`logs/` 已更新；固定结果已原子写入 `artifacts/dev-flow/implementations/result.json` = `{"conclusion": "succeeded"}`。