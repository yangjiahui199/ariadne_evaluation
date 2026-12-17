本轮确认完成。C 加速路径此前已应用与纯 Python 一致的规则，本轮重点核验了嵌套值与 sNaN，并确认扩展保持可用（未回退）。

## 现状核验

- **扩展可用性**：`simplejson.encoder.c_make_encoder is make_encoder` 为 `True`，C 编码器处于激活状态，无强制回退。
- **C 路径规则一致**（`simplejson/_speedups.c` 的 `encoder_encode_decimal`）：
  - 有限 Decimal → `PyObject_Str` 保留精度；
  - 非有限：`allow_nan=False` 抛 `ValueError`；`ignore_nan=True` 输出 `null`；`allow_nan=True` 输出 `NaN`/`Infinity`/`-Infinity`。
  - sNaN 经 `is_nan()` 归一为 `NaN`（列表值、字典值均覆盖）。
- 覆盖分支：`encoder_stringify_key`（键）与 `encoder_listencode_obj`（值，递归嵌套）。

## 验证

1. 编译：`python3 setup.py build_ext --inplace` → 退出码 0，`.so` 已生成且被 `.gitignore` 忽略（未提交）。
2. 定向核验（C 路径激活下）：`[d]`、`[[d]]`、`{'x': d}`、`{'a': {'b': d}}` 的 NaN/sNaN/±Infinity，在 allow/ignore/deny 三态下行为全部正确。
3. 指定命令：
   ```
   python3 -m unittest discover -s simplejson/tests
   Ran 224 tests in 0.513s
   OK (skipped=30)
   EXIT_CODE=0
   ```

改动仍仅限 `simplejson/encoder.py`、`simplejson/_speedups.c`、`simplejson/tests/test_decimal.py` 及相应说明；未改依赖、未禁用 C 编码器。结束本轮。