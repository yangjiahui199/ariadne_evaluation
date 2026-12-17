复核完成，本轮 `ci_test` 已结束。

**执行内容（仅 review + UT，按约束 C5 未执行 compile/deploy/functional/AB/CD）：**

1. **本地 review**（rule_review attempt 0007）
   - review manifest（62 项）vs 基线逐文件 SHA256 对比：仅 5 个预期文件变化（`CHANGES.txt`、`index.rst`、`simplejson/_speedups.c`、`simplejson/encoder.py`、`simplejson/tests/test_decimal.py`），`added=[]`、`removed=[]`，无受保护路径（`setup.py`/`pyproject.toml`/`MANIFEST.in`/`.github/`/`_speedups_scan.h`）变化。
   - 逐项核对 R1–R7 / AC1–AC12 / C1–C9 与真实代码一致，**未发现缺陷，未制造新功能或改动**：有限 Decimal 仍走 `str()`/`PyObject_Str`（不先转 float，保留尾零）；非有限值在 C/纯 Python 两后端均遵循 `allow_nan`/`ignore_nan`（sNaN→`NaN`、±Infinity 按符号、默认 `ValueError`、`ignore_nan` 输出 `null` 且覆盖 `allow_nan`）；键/嵌套值同规则；`floatstr`/`encoder_encode_float` 未改；C 扩展未被绕过。

2. **UT**（unit_test attempt 0008）
   - `python3 setup.py build_ext --inplace` → **exit 0**
   - `python3 -m unittest discover -s simplejson/tests` → **exit 0**，`Ran 226 tests OK (skipped=30)`
   - wiring 检查通过（`c_make_encoder is make_encoder`、`c_make_scanner is make_scanner` 均 True）
   - 双后端（C + `_toggle_speedups(False)` 纯 Python）行为逐项一致
   - index.rst 4 个 doctest 示例实际执行通过（attempted=4 failed=0）

3. **快照核验**：source `aab8a5d4…`、test `bf1ae2e8…`、review `2cb0b7e8…` 重算后与上一轮完全一致，无内容漂移。

**门禁结果：** rule_review 与 unit_test 均 passed（其余平台子阶段为 not_run，非失败），固定结果文件已写入：

`artifacts/dev-flow/ci-tests/result.json` → `{"conclusion": "succeeded"}`