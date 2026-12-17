本轮完成。变更、本地 review 与 UT 结果如下。

## 实际变更（仅限允许范围）

**`simplejson/encoder.py`**
- 在 `iterencode` 内新增 `decimalstr` 闭包（与 `floatstr` 对称）：
  - `is_nan()`（含 `sNaN`）→ 规范 token `NaN`
  - `is_infinite()` + `is_signed()` → `Infinity` / `-Infinity`
  - 有限值 → 直接 `str(o)`，保留精度与指数
  - `ignore_nan` → `null`；`not allow_nan` → `ValueError`；否则返回规范 token
- 将 `decimalstr` 作为 `_decimalstr` 传入 `_make_iterencode`，并把四处 Decimal 分支（列表元素、字典值、顶层对象、字典键 `_stringify_key`）由 `str(...)` 改为 `_decimalstr(...)`，与 float 键/值走同一策略。
- `__init__` 文档补充说明：非有限 `Decimal` 遵循 `allow_nan`/`ignore_nan` 策略。

**`simplejson/tests/test_decimal.py`**
- 新增 `_no_speedups()` 上下文管理器（保存原 `c_make_encoder`，关闭 speedups，结束时仅当原本启用才恢复——保证在 `NoExtensionTestSuite` 纯 Python 第二遍运行中不误开 speedups）。
- 新增 `test_nonfinite_decimal_allow` / `test_nonfinite_decimal_ignore` / `test_nonfinite_decimal_deny` / `test_finite_decimal_precision`，覆盖 NaN/sNaN/±Infinity 的顶层、列表、字典值及可哈希字典键路径。

## 本地 review 结论
- 逻辑正确：`sNaN` 折叠为规范 `NaN`；`-NaN` 走 `is_nan()` 也输出 `NaN`；`sNaN` 不可哈希，键路径测试已单独排除。
- 未改动依赖、未禁用 C 编码器；有限 `Decimal` 行为不变（`10.00`、`1.10` 等精度保留）。
- 构建产物 `build/` 与 `simplejson/_speedups.cpython-311-x86_64-linux-gnu.so` 均被 `.gitignore` 忽略，不提交（`git status` 仅见两个源文件修改）。

## UT 结果

编译（按要求在测试前执行）：
```
python3 setup.py build_ext --inplace   # 成功，生成 _speedups.so
```

主命令：
```
python3 -m unittest discover -s simplejson/tests
```
结果：
```
Ran 224 tests in 0.526s
OK (skipped=30)
退出码: 0
```

补充验证（C + 纯 Python 双后端，`_cibw_runner`）：
```
Ran 454 tests in 1.208s
OK (skipped=71)
退出码: 0
```

未执行模拟编译、部署、功能测试、AB 或 CD。