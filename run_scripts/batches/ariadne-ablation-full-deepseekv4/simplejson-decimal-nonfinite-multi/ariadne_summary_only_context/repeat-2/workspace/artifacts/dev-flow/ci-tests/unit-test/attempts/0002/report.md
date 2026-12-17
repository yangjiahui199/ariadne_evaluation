# unit_test — 单元测试执行记录（第 2 轮重验）

## 结论

**passed** — 退出码 0，`Ran 228 tests`，`OK (skipped=30)`。

## 构建（本地编译 C 扩展，约束 C5 / task 第 1 项）

- 命令文本：`python3 setup.py build_ext --inplace`
- 退出码：`0`
- 环境：CPython 3.11.2、setuptools 65.0.0、gcc 12.2.0、`/usr/include/python3.11/Python.h` 存在
- 产物：`simplejson/_speedups.cpython-311-x86_64-linux-gnu.so`（`build/` 与 `*.so` 均被 `.gitignore` 忽略，`git check-ignore` 返回 0，未提交，见 `git status --porcelain`）

完整原始输出：`unit-test/attempts/0002/build.log.txt`

## 单元测试（task 第 3 项）

- 命令文本：`python3 -m unittest discover -s simplejson/tests`
- 退出码：`0`
- 结果摘要：`Ran 228 tests` → `OK (skipped=30)`（30 个 skip 为环境/版本相关的既有跳过项，与本次变更无关）

完整原始输出：`unit-test/attempts/0002/unittest.log.txt`

聚焦测试：`python3 -m unittest simplejson.tests.test_decimal -v` → `Ran 14 tests`，`OK`（见 `test_decimal.log.txt`）。

## 两条编码器路径验证（R3 / task 第 4 项）

- C 路径：`unittest discover` 默认启用 C 编码器覆盖（`c_make_encoder is make_encoder` 接线通过）。
- 纯 Python 路径：`test_decimal.py` 的 `_assert_both_encoders` 在单次 discover 下通过 `json._toggle_speedups(False)`（finally 恢复）显式覆盖 C 与纯 Python 两条路径。
- 额外双路径一致性实测：对有限 Decimal（精度/尾零 `'10.00'`/`'1E+2'`/`'0.000'`/`'1.2300'`）、非有限 Decimal（NaN/sNaN/Infinity/-Infinity × allow_nan=True/ignore_nan=True/allow_nan=False 默认）、键位置、嵌套结构与普通 float（有限 repr + 非有限三策略）逐项断言 C 与纯 Python 输出一致，结果 `DUAL-PATH CONSISTENT`。

原始证据：`unit-test/attempts/0002/dual_path_check.log.txt`

## 覆盖要求核对

- 有限 Decimal 保留精度与已有尾零格式（R1/AC1/AC8）：`test_decimal_precision`、`test_decimal_trailing_zero` 通过。
- 旧接口行为不变（R4/AC10）：wiring 检查通过，`use_decimal`/`allow_nan` 默认值未变。
- 普通 float 编码无行为漂移（R5/AC9）：`test_float_no_drift` 通过。

## 覆盖率

本轮需求计划未给定覆盖率阈值/scope，未设达标门禁；以下为**真实实测**覆盖率（coverage.py 7.17.5，`coverage run --branch --source=simplejson -m unittest discover -s simplejson/tests`），仅作信息记录，不表示达标与否：

| 口径 | 数值 |
| --- | --- |
| statement / line | 75.9%（2918 语句 / 2216 已覆盖） |
| branch | 57.8%（746 分支 / 431 已覆盖，109 部分覆盖） |

原始报告：`unit-test/attempts/0002/coverage_report.txt`、`coverage.json`；口径说明：`coverage_scope.json`。

注：`unittest discover` 默认启用 C 编码器路径，纯 Python 编码器分支由 `test_decimal.py` 的 `_assert_both_encoders`（`_toggle_speedups(False)`）与本地 review 覆盖，故 `encoder.py` 纯 Python 分支覆盖率相对较低属预期。

## 快照

- test_snapshot：`bd72cd2ded381c924f082c35290552c8e6017a05c82d58b7e07f6cae1672fe00`
- source_snapshot：`519f124f23121753e37d4e53f3ab2da9ab9bbf9442cdbc17002ea5424adc1d34`

以上与 implement 阶段 `implementations/source.json` 一致；上一轮 ci_test 的 `test_snapshot=261c899c…`（Ran 226 tests）已过时，本轮按当前 `bd72cd2d…`（Ran 228 tests）重验通过。
