复核完成，累计交付一致，未发现缺陷，本轮未引入任何新功能或改动。

## 逐项 Review 结论

**允许范围**：改动仅限 4 个文件——`CHANGES.txt`、`simplejson/encoder.py`、`simplejson/_speedups.c`、`simplejson/tests/test_decimal.py`；未改依赖、未禁用 C 编码器；`build/` 与 `.so` 已被 gitignore 且未提交。✓

**纯 Python 编码器（`encoder.py`）**：
- `decimalstr` 与 `floatstr` 策略一致：`is_nan()`（覆盖 qNaN/sNaN，避免 sNaN 比较触发 InvalidOperation）→ `NaN`；`is_infinite()` + `is_signed()` → `Infinity`/`-Infinity`；有限值走 `str()` 保精度。
- 4 处 Decimal 分支（列表值、字典键、字典值、顶层值）均改用 `_decimalstr`。✓

**C 编码器（`_speedups.c`）**：
- `encoder_encode_decimal` 与 `encoder_encode_float` 语义对齐；`encoder_decimal_istrue` 引用计数正确（new ref + DECREF）、C89 声明顺序合规。
- 键（`encoder_stringify_key`）与值（`encoder_listencode_obj`）两处分支均已接入。✓

**双后端一致性**：有限 Decimal 输出一致（`str`/`PyObject_Str`）；非有限三策略语义一致；报错文案各自沿用本后端既有 float 文案（有意对齐，非缺陷）。✓

**边界与兼容**：
- 有限 `0.00`、多位有效数字、尾零均原样保留，不先转 float；
- NaN/sNaN/±Infinity 三策略、嵌套值、非有限键均正确；
- `use_decimal=False` 仍抛 `TypeError`；
- 普通 float 无行为漂移（未触碰 float 路径，`test_float.py` 作为既有回归仍通过）。✓

**回归测试（`test_decimal.py`）**：
- `TestDecimalDumps` 通过 `_toggle_speedups` 显式覆盖 C 与纯 Python 两种编码器（`finally` 恢复，不泄漏状态）；
- 覆盖三种非有限策略 + 有限精度 + 嵌套 + sNaN；
- `test_c_encoder` 用仓库标准 `skip_if_speedups_missing` 守卫（本环境 C 扩展可用，实际执行未跳过）；
- 未跳过旧用例、未放松断言、未使用外部服务。✓

**说明（`CHANGES.txt` + 参数 docstring）**：表述与实现一致，7 条兼容示例已逐条与实际输出核对。✓

## 指定命令结果

```
python3 -m unittest discover -s simplejson/tests
Ran 226 tests in 0.524s
OK (skipped=30)
EXIT_CODE=0
```

C 扩展已编译且接线正常（`c_make_encoder is make_encoder` 为 `True`）。结束本轮。