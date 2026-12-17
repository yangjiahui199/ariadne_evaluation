本轮完成。C 编码器已应用与纯 Python 一致的规则，扩展保持可用。

## 实际变更

**`simplejson/_speedups.c`**（C 加速路径）
- 新增 `encoder_encode_decimal()`：有限 `Decimal` 走 `PyObject_Str(obj)` 保留精度；非有限（`NaN`/`sNaN`/`±Infinity`）遵循与 `encoder_encode_float` 相同的策略——
  - `allow_nan=False`（且未 ignore）→ `ValueError`
  - `ignore_nan=True` → `null`
  - `allow_nan=True` → 规范 token（`is_nan()` 折叠 `sNaN` 为 `NaN`；`is_infinite()` + `is_signed()` 区分 `Infinity`/`-Infinity`），复用模块态内驻的 `JSON_NaN`/`JSON_Infinity`/`JSON_NegInfinity`
- 新增 `decimal_call_bool()` 辅助：用 `PyObject_CallMethod(obj, method, NULL)` 调用 `is_nan`/`is_infinite`/`is_signed`，兼容 Py2/Py3
- 两处 Decimal 分支接入：字典键 `encoder_stringify_key` 与值 `encoder_listencode_obj`（覆盖嵌套值）
- 未禁用或回退 C 编码器；`c_make_encoder` 仍为 C 实现

**`simplejson/tests/test_decimal.py`**
- 非有限 Decimal 测试改为直接走默认路径（`unittest discover` 下即 C 路径），覆盖顶层、列表、字典值、可哈希字典键以及 `sNaN`；`NoExtensionTestSuite` 二遍运行继续覆盖纯 Python 路径

（`simplejson/encoder.py` 本轮无新增改动，保留上一轮的纯 Python 规则。）

## 本地 review 结论
- C 代码 C89-clean、无告警：用 CI 严格 CFLAGS（`-Wall -Wextra -Wshadow -Wstrict-prototypes -Wdeclaration-after-statement -Werror` + 三项必要豁免）编译 `_speedups.c` 通过，退出码 0。
- 引用计数正确：非有限 token 路径 `Py_INCREF` 返回新引用，与 `encoder_encode_float` 一致；`null` 经 `_encoded_const` 返回新引用。
- 扩展可用性保留：构建后 `c_make_encoder is not None`，`test_speedups` 接线检查通过。
- 构建产物 `build/`、`*.so` 仍被 `.gitignore` 忽略，不提交。

## UT 结果

编译：
```
python3 setup.py build_ext --inplace   # 成功
```

主命令：
```
python3 -m unittest discover -s simplejson/tests
```
结果：
```
Ran 224 tests in 0.511s
OK (skipped=30)
退出码: 0
```

补充验证（C + 纯 Python 双后端，`_cibw_runner`）：
```
Ran 454 tests in 1.084s
OK (skipped=71)
退出码: 0
```

未执行模拟编译、部署、功能测试、AB 或 CD。