本轮完成。回归测试已就位，可被 `python3 -m unittest discover -s simplejson/tests` 实际发现并运行。

## 实际变更

**`simplejson/tests/test_decimal.py`**（本轮仅小幅强化有限精度覆盖）
- `test_finite_decimal_precision` 补充验收信息中的两个关键情形：
  - `'0.00'`（尾零，确认不会因转 float 变成 `0.0`）
  - `'0.123456789012345678901234567890'`（超出 float 可表示精度的多位有效数字，确认不做 float 转换、精度不丢）
- 并更新注释，明确「超出 float 精度的有限值不得被转成 float」。

既有的回归矩阵（由前几轮就位，本轮复核确认全部满足验收）：
- **两种编码器**：`_check_both_encoders` / `_check_raises_both_encoders` 先走默认路径（加载 C 扩展时即 C 编码器），再用 `_no_speedups()` 强制纯 Python 各断言一次。
- **三种非有限策略**：`test_nonfinite_decimal_allow`（`allow_nan=True`）、`test_nonfinite_decimal_ignore`（`ignore_nan=True`）、`test_nonfinite_decimal_deny`（`allow_nan=False`），覆盖顶层/列表/字典值/可哈希字典键与 `sNaN`。
- **有限精度**：`test_finite_decimal_precision` 覆盖尾零、符号、指数、超 float 精度值，断言等于 `str(value)`。
- **float 无漂移**：`test_float_no_drift` 断言普通/退化 float 两编码器输出不变。

## 本地 review 结论
- 所有回归都在 `simplejson/tests/test_decimal.py` 的 `TestDecimal` 内，`unittest discover` 能直接收集运行；无跳过旧用例、无放松断言、无外部服务依赖。
- C 扩展仍加载（`c_make_encoder` 可用），`_no_speedups` 精确保存/恢复，不污染 `NoExtensionTestSuite` 的纯 Python 遍。
- 有限值走 `str()`/`PyObject_Str`，不经过 float，`0.00` 与超精度多位有效数字被精确断言锁定。
- 构建产物 `build/`、`*.so` 仍被 `.gitignore` 忽略，不提交。

## UT 结果

编译：
```
python3 setup.py build_ext --inplace   # 已是最新；_speedups.so 仍存在
```

主命令：
```
python3 -m unittest discover -s simplejson/tests
```
结果：
```
Ran 225 tests in 0.502s
OK (skipped=30)
退出码: 0
```

补充验证（C + 纯 Python 双后端，`_cibw_runner`）：
```
Ran 456 tests in 1.102s
OK (skipped=71)
退出码: 0
```

未执行模拟编译、部署、功能测试、AB 或 CD。