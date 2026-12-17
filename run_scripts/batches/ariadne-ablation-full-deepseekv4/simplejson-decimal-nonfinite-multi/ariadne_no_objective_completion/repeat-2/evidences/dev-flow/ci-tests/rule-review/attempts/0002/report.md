# rule_review — 本地 review（TODO-5，attempt 0002）

## 结论

通过。当前工作树相对基线（HEAD `eaca6cd5`）的实际变更仅涉及三个允许文件：

- `simplejson/encoder.py`
- `simplejson/_speedups.c`（仅 Decimal 相关分支）
- `simplejson/tests/test_decimal.py`

无依赖改动、无 C 编码器禁用、无浮点路径改动；`build/` 与 `.so` 被 `.gitignore` 覆盖，不提交。

## 变更文件核验

`git diff --name-only`（tracked，未提交）：

```
simplejson/_speedups.c
simplejson/encoder.py
simplejson/tests/test_decimal.py
```

`git status --porcelain --ignored` 显示 `build/` 与 `simplejson/_speedups.cpython-311-x86_64-linux-gnu.so` 为 ignored（`!!`），不会被提交。

## 逐文件 review

### simplejson/encoder.py（纯 Python 编码器）

- 文档字符串补充非有限 Decimal 策略说明（`allow_nan`/`ignore_nan`、sNaN 归一到 NaN）。
- 新增闭包 `decimalstr`（约 375–394 行）：`is_finite()` 直接 `str(o)`；`is_nan()`（含 sNaN）→ `NaN`；`is_infinite() and is_signed()` → `-Infinity`；否则 → `Infinity`；随后 `ignore_nan` 优先输出 `null`，`allow_nan=False` 抛 `ValueError`。
- `_make_iterencode` 增加 `_decimalstr` 形参，`iterencode` 传入 `decimalstr`。
- Decimal 值分支（列表元素、字典值、顶层对象）由 `str(value)` 改为 `_decimalstr(value)`；字典键分支由 `str(key)` 改为 `_decimalstr(key)`。
- `floatstr` 与所有 `isinstance(value, float)` 分支均未改动（浮点路径无漂移）。

### simplejson/_speedups.c（C 加速编码器）

- 新增前置声明与实现 `encoder_encode_decimal`（约 2835–2901 行）：与 `encoder_encode_float` 同构——`is_finite()` 为真 → `PyObject_Str`；`!allow_or_ignore_nan` → `ValueError`；`JSON_IGNORE_NAN` → `_encoded_const(state, Py_None)`；否则 `is_nan()`（sNaN 亦命中）→ `JSON_NaN`，`is_infinite()` 后 `is_signed()` 分流 `JSON_NegInfinity`/`JSON_Infinity`。
- `encoder_stringify_key` 的 Decimal 分支（约 1066–1068 行）由 `PyObject_Str` 改为 `encoder_encode_decimal`。
- `encoder_listencode_obj` 的 Decimal 分支（约 3160–3164 行）由 `PyObject_Str` 改为 `encoder_encode_decimal`。
- `encoder_encode_float`（约 2790–2833 行）与浮点相关代码未改动。
- 未禁用 C 编码器、未强制回退；`make_encoder` 仍为导出的 C `Encoder`。

### simplejson/tests/test_decimal.py（测试）

- `NUMS` 增加 `"1.50"`（尾零）。
- 新增 7 个用例：`test_decimal_nonfinite_deny/ignore/allow/nested/key`、`test_decimal_trailing_zeros`、`test_float_no_drift`，覆盖非有限 Decimal 策略、嵌套值与字典键、有限精度与尾零、普通 float 无漂移。

## 快照

- source_snapshot: `63751be015d0749b51e4002e5766e2292da727b10128da601e0f209a52e2ddf4`（相对前次未变）
- test_snapshot: `b39423180f0f29b5ce2e84782d53939a75847c00dc86d08d3b3e0ac71b51a322`（相对前次 `508bbf6e…` 变化：`test_decimal.py` 内容更新）
- review_snapshot: `cb1ddb27808799d68f95e66e2dc45d920518097f1f07f5feddb3e267bbe03a97`（相对前次 `f2decb8f…` 变化）
