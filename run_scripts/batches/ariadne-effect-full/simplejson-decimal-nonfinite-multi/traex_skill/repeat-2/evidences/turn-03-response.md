本轮完成。变更与验证如下：

## 变更内容

**`simplejson/_speedups.c`**（C 加速路径，仅 Decimal 相关分支）
- 新增 `decimal_method_truth()`：零参数调用 Decimal 谓词方法并返回布尔真值。
- 新增 `encoder_encode_decimal()`：有限 Decimal 仍走 `PyObject_Str` 保留精度；非有限值（NaN、sNaN、±Infinity）映射为规范 token，并按与 `encoder_encode_float` 完全一致的方式应用 `allow_or_ignore_nan`：`ignore_nan` → `null`，未开 `allow_nan` → `ValueError`，`allow_nan` → `NaN`/`Infinity`/`-Infinity`（`sNaN` → `NaN`）。
- 将两处 Decimal 编码点（`encoder_stringify_key` 的键、`encoder_listencode_obj` 的值，含嵌套值）从 `PyObject_Str` 改为 `encoder_encode_decimal`。C 扩展保持启用，无强制回退。

**`simplejson/tests/test_decimal.py`**
- 移除上一轮的 `_toggle_speedups` setUp/tearDown，使 `TestDecimalNonFinite` 成为后端无关测试：默认 `unittest discover` 走 C 路径，`NoExtensionTestSuite` 走纯 Python 路径，两条路径都覆盖嵌套值与 sNaN。

## 本地验证

编译（按要求）：
```
python3 setup.py build_ext --inplace   # 成功
```

指定 UT 命令：
```
python3 -m unittest discover -s simplejson/tests
```
- 退出码：`0`
- 结果：`Ran 226 tests in 0.552s` — `OK (skipped=30)`

额外双后端确认（`_cibw_runner`，C + 纯 Python 两遍）：
```
python3 -m simplejson.tests._cibw_runner .
```
- 退出码：`0`
- 结果：`Ran 458 tests in 1.195s` — `OK (skipped=71)`

`git status` 仅显示 `_speedups.c`、`encoder.py`、`test_decimal.py` 三个改动（另有既存的 `.trae/`）；`build/` 与 `.so` 由 `.gitignore` 覆盖，未提交。

## 过程说明

中途 C 首版实现把 `is_finite` 的真值误当作“非有限”判断（逻辑取反），导致有限 Decimal 报错、sNaN 未归一化；已修正并重编译，随后全绿。本轮只做 review 和 UT，未执行模拟编译、部署、功能测试、AB 或 CD。