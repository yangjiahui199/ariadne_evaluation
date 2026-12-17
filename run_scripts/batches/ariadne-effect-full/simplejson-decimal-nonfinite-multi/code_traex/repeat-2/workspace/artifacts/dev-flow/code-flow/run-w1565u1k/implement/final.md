完成。

实现阶段已按需求计划落实并通过本地核验，固定结果文件 `artifacts/dev-flow/implementations/result.json` 已写入 `{"conclusion": "succeeded"}`。

**实现内容**（改动仅限允许目录）：

1. **`simplejson/encoder.py`**（纯 Python 后端）
   - `iterencode` 内新增 `decimalstr` 闭包：非有限 Decimal 按 `is_nan`/`is_infinite`/`is_signed` 分类，遵循 `allow_nan`/`ignore_nan`；有限 Decimal 保持 `str(d)` 精确输出。
   - `_iterencode_list`/`_iterencode_dict`/`_iterencode`/`_stringify_key` 四处 Decimal 分支改用 `_decimalstr`；并补充 docstring。

2. **`simplejson/_speedups.c`**（C 后端）
   - 新增 `encoder_encode_decimal`，复用 `JSON_NaN/JSON_Infinity/JSON_NegInfinity` 与 `JSON_IGNORE_NAN/JSON_ALLOW_NAN` 语义；`encoder_stringify_key` 与 `encoder_listencode_obj` 的 Decimal 分支改调用它。

3. **`simplejson/tests/test_decimal.py`**：新增 `test_decimal_nonfinite_allow/ignore/deny/nested/key` 五个用例，覆盖 NaN/sNaN/-NaN/Infinity/-Infinity 及默认 `allow_nan=False`（sNaN 不可哈希，key 用例排除）。

4. **`index.rst`**：补充非有限 Decimal 遵循 `allow_nan/ignore_nan` 的说明。

**核验结果**：
- 严格 CFLAGS（含 `-Wdeclaration-after-statement -Werror`）编译通过。
- `c_make_encoder`/`c_make_scanner` 接线正确。
- `_cibw_runner` 全套 456 测试通过（C 路径 + 纯 Python 路径），跨后端一致性断言通过。
- 门禁四项全部 `passed`：`todos_implemented`、`diff_valid`、`scope_valid`、`snapshot_recorded`。

正式 CI 验证（todo-4）留给 `ci_test` 阶段；本阶段实现状态为“已实现，待 CI 验证”。