复核完成：累计交付在实现、边界、回归测试与说明上一致，未发现缺陷，本轮未新增或改动任何代码。

## 逐项 review 结论

**实现一致性（允许范围：`encoder.py`、`_speedups.c` 的 Decimal 分支）**
- 纯 Python：`decimalstr` 先 `is_finite()` 走 `str()`（保精度/尾零、不转 float），再 `is_nan()` → `NaN`、`is_signed()` → `-Infinity`、否则 `Infinity`，随后按 `ignore_nan`→`null`、`allow_nan=False`→`ValueError` 分支。4 处 Decimal 分支（列表项、字典键、字典值、顶层）均已接入 `_decimalstr`，无遗漏的 `str(Decimal)` 路径。
- C：`encoder_encode_decimal` 逻辑与 Python 一致（`decimal_check_method` 依次调用 `is_finite`/`is_nan`/`is_signed`），已接入 `encoder_stringify_key` 与 `encoder_listencode_obj`（嵌套值经递归命中），前置声明齐全。sNaN 经 `is_nan()` 归一为 `NaN`。
- 两后端行为一致，C 编码器未禁用/未强制回退（`c_make_encoder is make_encoder` → True）。

**边界与回归（`test_decimal.py`）**
- 有限精度/尾零：`test_decimal_encode` + `test_finite_decimal_precision_both_encoders`（含 `Decimal('0.00')` → `'0.00'`、`10.00`、多有效位）。
- 三种非有限策略：`allow`/`ignore`/`deny` 单后端用例 + `test_decimal_nonfinite_policies_both_encoders`（双后端矩阵，覆盖 `NaN`/`sNaN`/`±Infinity`）。
- 嵌套与键：`test_decimal_nonfinite_nested`（含嵌套 sNaN）、`test_decimal_nonfinite_key`。
- float 无漂移：`test_float_no_drift_both_encoders`。
- 双后端验证：`_dumps_both_encoders` / `_assert_raises_both_encoders` 显式切换，无 C 扩展时按设计 skip（非跳过旧用例）。

**说明一致性（`CHANGES.txt`、`index.rst`、`encoder.py` docstring）**
- `CHANGES.txt` 顶部新增 `4.1.2 (unreleased)` 条目，写明有限精度不变与非有限 `allow_nan`/`ignore_nan` 行为。
- `index.rst` 扩展「Using Decimal instead of float」小节，含可执行 doctest 兼容例子；`allow_nan`/`use_decimal`/`ignore_nan` 参数说明同步补充非有限 Decimal。
- `python3 -m doctest index.rst` 通过，示例与实际实现一致。

## UT 记录

命令：
```
python3 -m unittest discover -s simplejson/tests
```
退出码：`0`
结果：`Ran 228 tests in 0.535s` → `OK (skipped=30)`。

仅做了本地 review 与 UT，未执行模拟编译、部署、功能测试、AB 或 CD。构建目录 `build/` 与 `.so` 仍被 `.gitignore` 忽略，不会提交。