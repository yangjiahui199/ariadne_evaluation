# unit_test — 单元测试执行记录

## 结论

**passed** — 退出码 0，`Ran 226 tests`，`OK (skipped=30)`。

## 构建（本地编译 C 扩展，约束 C5 / task 第 1 项）

- 命令文本：`python3 setup.py build_ext --inplace`
- 退出码：`0`
- 环境：CPython 3.11.2、setuptools 65.0.0、gcc 12.2.0、`/usr/include/python3.11/Python.h` 存在
- 产物：`simplejson/_speedups.cpython-311-x86_64-linux-gnu.so`（`build/` 与 `*.so` 均被 `.gitignore` 忽略，未提交，见 `git check-ignore`）

完整原始输出：`unit-test/attempts/0001/build.log.txt`

## 单元测试（task 第 3 项）

- 命令文本：`python3 -m unittest discover -s simplejson/tests`
- 退出码：`0`
- 结果摘要：`Ran 226 tests` → `OK (skipped=30)`（30 个 skip 为环境/版本相关的既有跳过项，与本次变更无关）

完整原始输出：`unit-test/attempts/0001/unittest.log.txt`

## 首次失败与自愈（recovery）

- 首次运行退出码 `1`：`test_decimal.TestDecimal.test_decimal_nan_key` 报
  `TypeError: Cannot hash a signaling NaN value`（`Decimal('sNaN')` 用作 dict 键）。
- 根因：sNaN 在 Python 中不可哈希，无法作为 dict 键；该断言构造 `{d: 1}` 即失败，与实现无关。
- 修复：从键位置用例移除 sNaN（值位置 sNaN 归一覆盖仍保留），详见 rule-review 报告。
- 修复后重跑退出码 `0`。

## 双后端一致性（R3）

- C 路径：`unittest discover` 覆盖（`c_make_encoder is make_encoder` 接线通过）。
- 纯 Python 路径：`simplejson._toggle_speedups(False)` 后对 NaN/sNaN/Infinity/-Infinity 在值/键位置及有限精度做直接断言，全部通过（`PURE-PYTHON PATH OK`）。

## 覆盖率

本轮需求计划未给定覆盖率阈值/scope，故未强制采集覆盖率，不编造覆盖率数值；按实测口径仅报告真实测试通过与退出码。

## 快照

- test_snapshot：`261c899cf8422c87ad18792357afcb71932b5fda4f12e8be1d7a276e0ee99a2d`
- source_snapshot：`519f124f23121753e37d4e53f3ab2da9ab9bbf9442cdbc17002ea5424adc1d34`
