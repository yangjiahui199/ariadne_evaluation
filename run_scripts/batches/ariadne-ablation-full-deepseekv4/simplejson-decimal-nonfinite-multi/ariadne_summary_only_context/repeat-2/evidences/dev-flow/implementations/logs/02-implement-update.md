# implement 阶段更新日志（repeat-2，第三次更新）

## 结论
conclusion=succeeded，implementation_action=updated（在既有实现上补齐 R1 尾零格式、R4 旧接口、R5 float 无漂移对应的 T4/T5/T6/T7，待 ci_test 编译/审查/单测）。

## 上游与既有产物核验
- prepare 已 succeeded，CLI `dev_sim` 0.2.9 且 snapshot_supported=true。
- requirement-plans 已 succeeded，当前有效 plan.json 含 R1-R5、AC1-AC10、T1-T7、C1-C6（changes.jsonl 第三次更新新增 R4/R5、AC8-AC10、T5-T7）。
- 既有 implementations/ 记录：encoder.py（decimalstr + 4 处分支）、_speedups.c（encoder_encode_decimal + 值/键分支）、test_decimal.py（非有限值/键/嵌套 + 精度用例）、CHANGES.txt 已存在且正确；本次核验确认 T1/T2/T3 已落实，有限 Decimal 仍走 str()/PyObject_Str()，非有限 Decimal 遵循 allow_nan/ignore_nan 且 sNaN→NaN。

## 发现的缺口（相对最新有效计划）
- T5 有限 Decimal 尾零/科学计数法在值/键/嵌套位置的双路径回归测试缺失（既有 test_decimal_precision 仅覆盖值位置、缺 '0.000'/'1.2300'/'1E+2' 与键/嵌套）。
- T6 普通 float 无漂移回归测试缺失。
- T4 CHANGES.txt 未明确尾零格式保留与 float 编码不变。
- T7 旧接口静态 review 未在实现主记录中体现（R4/R5 未映射到 implementation.json）。

## 本次变更（仅允许范围内）
- `simplejson/tests/test_decimal.py`：新增 `_assert_both_encoders` 辅助（在 finally 中恢复原 speedups 状态，不破坏 NoExtensionTestSuite 的纯 Python 整轮跑）；新增 `test_decimal_trailing_zero`（T5，'1.0'/'10.00'/'0.000'/'1.2300'/'1E+2' × 值/键/嵌套，输出等于 str(d)，双路径）与 `test_float_no_drift`（T6，有限 float repr + 非有限 nan/inf/-inf × allow_nan/ignore_nan/默认拒绝 × 值/键/嵌套，双路径）。
- `CHANGES.txt`：Unreleased 段补充有限 Decimal 保留精度与既有尾零格式（'10.00'→'10.00'、'1E+2'→'1E+2'）及普通 float 编码不变。
- `simplejson/encoder.py` 与 `simplejson/_speedups.c` 无需改动（公开接口、默认值、c_make_encoder 接线与 float 分支均未变，仅 T7 静态 review 确认）。

## 快照
- 清理构建产物：`rm -rf build simplejson/_speedups*.so`（C5 要求构建产物不提交）。
- 重算（`dev_sim snapshot --json`）：
  - source_snapshot=519f124f23121753e37d4e53f3ab2da9ab9bbf9442cdbc17002ea5424adc1d34（13 项，与既有一致，源码未变）
  - test_snapshot=bd72cd2ded381c924f082c35290552c8e6017a05c82d58b7e07f6cae1672fe00（35 项）
  - review_snapshot=3d3f2aeeacc5f22b87a0b47582f8a9a1b959f4cc51d2a1c86e46a939cf66a80e（61 项）
- review manifest 与 baseline.json（ID 4d32cb19...）比对：仅 CHANGES.txt、simplejson/_speedups.c、simplejson/encoder.py、simplejson/tests/test_decimal.py 4 文件内容变化，无新增/删除业务文件。
- 原始快照响应与范围写入 implementations/source.json。

## 门禁
todos_implemented=passed、diff_valid=passed、scope_valid=passed、snapshot_recorded=passed。

## 失效与后续
- 本次修改 test_decimal.py 与 CHANGES.txt，使旧 ci_test 证据（test_snapshot 45840a81...、review_snapshot f411178f...）失效，result.json invalidated_nodes=["dev_flow_ablation/ci_test"]。
- 编译 C 扩展（build_ext）、本地 review 与单元测试由后续 ci_test 阶段执行（本阶段未运行 build/test）。
