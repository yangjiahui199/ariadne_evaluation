# 实现本地 review 记录

- 时间: 2026-12-06T08:38:48Z
- 范围: 仅允许文件 simplejson/encoder.py、simplejson/_speedups.c（Decimal 分支）、simplejson/tests/test_decimal.py

## 变更审查

1. simplejson/encoder.py
   - 新增 `decimalstr` 闭包，与 `floatstr` 同构：`is_finite()→str(d)`、`is_nan()→'NaN'`（含 sNaN）、`is_infinite() and is_signed()→'-Infinity'`、否则 `'Infinity'`；随后 `ignore_nan→'null'`、`not allow_nan→ValueError`。
   - `_make_iterencode` 增加 `_decimalstr` 参数，`iterencode` 调用处传入 `decimalstr`。
   - 4 处 Decimal 分支（`_iterencode_list` 值、`_iterencode_dict` 值、`_stringify_key` 键、`_iterencode` 顶层）由 `str(...)` 改为 `_decimalstr(...)`。
   - `__init__` 文档字符串补充 use_decimal 下非有限 Decimal 遵循 allow_nan/ignore_nan 说明。

2. simplejson/_speedups.c
   - 新增 `encoder_encode_decimal`，复用 `s->allow_or_ignore_nan` 与 interned `JSON_NaN/JSON_Infinity/JSON_NegInfinity` 及 `_encoded_const(Py_None)`；有限值走 `PyObject_Str` 保留精度；sNaN 归一到 NaN。
   - `encoder_listencode_obj` 值分支与 `encoder_stringify_key` 键分支改为调用 `encoder_encode_decimal`。

3. simplejson/tests/test_decimal.py
   - 新增 `test_decimal_nonfinite_deny/ignore/allow/nested/key`，覆盖三策略 × NaN/sNaN/±Infinity ×（标量/列表值/字典值/字典键）；沿用 `self.dumps` 断言 dump/dumps 一致；sNaN 不可哈希，键用例跳过。

## 结论

- diff 仅涉及 3 个允许文件（+147/-7），无占位、无冲突、无残缺。
- 依赖未改动；C 编码器未禁用（`simplejson.encoder.c_make_encoder is make_encoder` 校验成立）。
- 有限 Decimal 精度保持不变（既有 test_decimal 用例通过）。
