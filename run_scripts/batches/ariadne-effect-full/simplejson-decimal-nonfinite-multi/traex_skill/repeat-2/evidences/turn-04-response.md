本轮完成。本轮无需改动 `encoder.py`／`_speedups.c`——有限 Decimal 的精度与尾零格式、普通 float 行为在前两轮已由 `str()`／`PyObject_Str()` 及未触碰的 float 分支正确保持；本轮补充了显式回归测试来验证这些性质。

## 变更内容

**`simplejson/tests/test_decimal.py`**
- 新增 `TestDecimalFinitePrecision`：
  - `test_finite_decimal_precision`：断言有限 Decimal（含 `10.00`、`0.000` 等尾零）序列化结果精确等于 `str()`，并覆盖嵌套（列表、字典值）场景。
  - `test_float_behavior_unchanged`：断言普通 float（`3.5`）以及 `inf`/`-inf`/`nan` 的 `allow_nan`、`ignore_nan`、默认拒绝行为无漂移。
  - 通过 `_for_each_encoder` 辅助方法在测试内显式遍历 `_toggle_speedups(True/False)`，**分别验证 C 与纯 Python 两种编码器**；`tearDown` 恢复进入前的 speedups 状态，避免污染 `NoExtensionTestSuite`。

## 本地验证

编译（按要求）：
```
python3 setup.py build_ext --inplace   # 成功（无变更，增量无重编）
```

指定 UT 命令：
```
python3 -m unittest discover -s simplejson/tests
```
- 退出码：`0`
- 结果：`Ran 228 tests in 0.545s` — `OK (skipped=30)`

额外双后端确认（`_cibw_runner`，C + 纯 Python 两遍，含新测试在两种编码器下的显式遍历）：
```
python3 -m simplejson.tests._cibw_runner .
```
- 退出码：`0`
- 结果：`Ran 462 tests in 1.133s` — `OK (skipped=71)`

`git status` 仅显示 `_speedups.c`、`encoder.py`、`test_decimal.py` 三个改动（另有既存的 `.trae/`）；构建产物仍被 `.gitignore` 覆盖，未提交。

本轮只做 review 和 UT，未执行模拟编译、部署、功能测试、AB 或 CD。