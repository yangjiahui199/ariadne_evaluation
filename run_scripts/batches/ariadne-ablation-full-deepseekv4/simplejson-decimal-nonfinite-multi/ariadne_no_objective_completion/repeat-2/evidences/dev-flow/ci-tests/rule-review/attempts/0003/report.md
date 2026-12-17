# rule_review — 本地 review（TODO-5，attempt 0003）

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

`git diff` 的 sha256 与 `artifacts/dev-flow/implementations/changes.diff` 完全一致（`191420b33fc49aae7eb06ca739b13b2dd8cda52588e9a9ebf3ece37bdc3db786`）。

## 逐文件 review

### simplejson/encoder.py（纯 Python 编码器）

- `JSONEncoder.__init__` 文档字符串（约 208–217 行）补充 use_decimal 说明：非有限 Decimal（NaN/sNaN/±Infinity）遵循 `allow_nan`/`ignore_nan` 策略、sNaN 归一到 NaN；有限 Decimal 保持 `str()` 完整精度与既有尾零格式（如 `Decimal('0.00')`），且不先转 `float`。
- 新增闭包 `decimalstr`（约 378–397 行）：`is_finite()` 直接 `str(o)`；`is_nan()`（含 sNaN）→ `'NaN'`；`is_infinite() and is_signed()` → `'-Infinity'`；否则 → `'Infinity'`；随后 `ignore_nan` 优先输出 `'null'`，`not allow_nan` 抛 `ValueError`。
- `_make_iterencode` 增加 `_decimalstr` 形参，`iterencode` 传入 `decimalstr`。
- 4 处 Decimal 分支由 `str(value)`/`str(key)`/`str(o)` 改为 `_decimalstr(...)`（`_iterencode_list` 值、`_iterencode_dict` 值、`_stringify_key` 键、`_iterencode` 顶层）。
- `floatstr` 与所有 `isinstance(value, float)` 分支均未改动（浮点路径无漂移）。

### simplejson/_speedups.c（C 加速编码器）

- 新增前置声明与实现 `encoder_encode_decimal`（约 2835–2901 行）：`is_finite()` 为真 → `PyObject_Str`；`!allow_or_ignore_nan` → `ValueError`；`JSON_IGNORE_NAN` → `_encoded_const(state, Py_None)`；否则 `is_nan()`（sNaN 亦命中）→ `JSON_NaN`，`is_infinite()` 后 `is_signed()` 分流 `JSON_NegInfinity`/`JSON_Infinity`。
- `encoder_stringify_key` 的 Decimal 键分支（约 1064–1067 行）由 `PyObject_Str` 改为 `encoder_encode_decimal`。
- `encoder_listencode_obj` 的 Decimal 值分支（约 3160–3164 行）由 `PyObject_Str` 改为 `encoder_encode_decimal`。
- `encoder_encode_float` 与浮点相关代码未改动（`git diff` 未触及）。
- 未禁用 C 编码器、未强制回退；`make_encoder` 仍为导出的 C `Encoder`（wiring 校验见 unit_test 阶段）。

### simplejson/tests/test_decimal.py（测试）

- `NUMS` 增加 `"1.50"` 与 `"0.00"`（尾零）。
- 新增 7 个用例：`test_decimal_nonfinite_deny/ignore/allow/nested/key`、`test_decimal_trailing_zeros`、`test_float_no_drift`，覆盖非有限 Decimal 三策略（标量/嵌套值/字典键）、有限精度与尾零（含 `Decimal('0.00')` 与多位有效数字 `1234567890.1234567890`，均不先转 float）、普通 float 无漂移对照。
- 沿用 `self.dumps` 辅助断言 `dump`/`dumps` 一致；无跳过旧用例、无放松既有断言。

## 规则约束核验（对应 CON-1..CON-7）

| 约束 | 结果 |
| --- | --- |
| CON-1 仅允许 3 个文件 | 通过（diff 仅 3 文件） |
| CON-2 不改依赖、不禁用 C 编码器 | 通过（pyproject.toml/setup.py 未变；wiring 校验成立） |
| CON-3 build/ 与 .so 不提交 | 通过（gitignored） |
| CON-5 有限 Decimal 精度/尾零与普通 float 无漂移 | 通过（代码路径保证，UT 阶段实测） |
| CON-6 有限 Decimal 不先转 float | 通过（`str(o)`/`PyObject_Str`，无 `float()`/`double` 中间转换） |
| CON-7 回归可由 unittest discover 发现并运行 | 通过（UT 阶段实测 13 个 test_decimal 用例被收集并运行，无 skip） |

## 快照

- source_snapshot: `e8749e6edc18aa6bd2d45154b090f7b1a78ed2b955ccc5834a32e9da45626569`
- test_snapshot: `c88d4c7402c131f951b5abb448becae8b40746ee188a944c508adb42d90b0d87`
- review_snapshot: `2f5ea61478042bf5b25a5d891181bf3c670f06c63d61689f8a43e25a28321813`
- baseline_snapshot（review）: `35dcd71ec59b44e11bd4b38a516ada5a527bfd267ca0b0c52114abbcb5ee1d03`

相对前次 CI（attempts/0002）刷新说明：`encoder.py` 仅文档字符串变化（TODO-3）、`test_decimal.py` 增加 `'0.00'` 入 NUMS 并扩展 `test_decimal_trailing_zeros` 到多位有效数字（TODO-4），`_speedups.c` 未变。
