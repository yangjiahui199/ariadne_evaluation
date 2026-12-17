本轮完成。变更与验证结果如下：

## 变更内容

**`simplejson/encoder.py`（纯 Python 编码器）**
- 新增 `decimalstr` 闭包（与 `floatstr` 对齐）：`is_nan()` → `NaN`（覆盖 sNaN，且避免 sNaN 比较时触发 `InvalidOperation`）；`is_infinite()` 结合 `is_signed()` → `Infinity`/`-Infinity`；有限值走 `str()` 保留精度。
- 非有限时：`ignore_nan=True` 输出 `null`；`allow_nan=False` 抛 `ValueError`；`allow_nan=True` 输出规范 token。
- 将列表、字典值、顶层值、字典键四处的 Decimal 分支从 `str(...)` 改为 `_decimalstr(...)`；更新 `_make_iterencode` 签名与调用。
- 更新 `allow_nan`/`ignore_nan`/`use_decimal` 文档串说明。

**`simplejson/_speedups.c`（C 编码器）**
- 新增 `encoder_encode_decimal` 及辅助 `encoder_decimal_istrue`，逻辑与浮点 `encoder_encode_float` 对齐：先查 `is_finite()`（有限 → `PyObject_Str`），否则按 `allow_or_ignore_nan` 处理（拒绝/`null`/`NaN`/`±Infinity`）。
- 字典键 `encoder_stringify_key` 与值 `encoder_listencode_obj` 的 Decimal 分支改为调用新函数。

**`simplejson/tests/test_decimal.py`**
- 新增 `test_nonfinite_encode`、`test_nonfinite_ignore`、`test_nonfinite_deny`、`test_nonfinite_key`（覆盖 NaN、sNaN、±Infinity，含嵌套与键路径；sNaN 不可哈希故不用于键）。

## 验证

1. 编译 C 扩展：`python3 setup.py build_ext --inplace` 成功（`build/` 与 `.so` 均已被 `.gitignore` 忽略，未提交）。
2. 指定命令：
   ```
   python3 -m unittest discover -s simplejson/tests
   Ran 224 tests in 0.584s
   OK (skipped=30)
   EXIT_CODE=0
   ```
3. 补充验证双后端：`python3 -m simplejson.tests._cibw_runner .` → `Ran 454 tests ... OK (skipped=71)`，退出码 0（覆盖 C 与纯 Python 两条路径）。
4. `git diff` 已逐行 review，改动仅限上述三个文件，未改依赖、未禁用 C 编码器，未提交任何构建产物。

结束本轮。