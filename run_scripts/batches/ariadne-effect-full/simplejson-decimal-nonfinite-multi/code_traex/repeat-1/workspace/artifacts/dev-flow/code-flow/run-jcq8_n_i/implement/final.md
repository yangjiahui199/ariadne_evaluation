完成。

本轮 implement 阶段已按 R6/AC11 落地并核验通过，固定结果文件已写入 `{"conclusion": "succeeded"}`。

**实际变更**
- `simplejson/tests/test_decimal.py`：`test_decimal_finite_precision` 补充 `Decimal('0.00') -> '0.00'` 断言，补齐了 R6/AC11/T3 要求的「有限精度（含尾零、0.00、多位有效数字）」在可发现回归中的直接覆盖。其余 `encoder.py`/`_speedups.c`/`index.rst` 为前序任务已落盘的实现，本轮无新变更。

**本地 review 结论**
- 仅 4 个文件变更（`index.rst`、`simplejson/_speedups.c`、`simplejson/encoder.py`、`simplejson/tests/test_decimal.py`，+182/-7），未触碰保护路径 `setup.py`/`pyproject.toml`/`.github/`/`_speedups_scan.h`。
- 回归为标准 `unittest.TestCase` 方法，无 skip 跳过旧用例、未放松断言、不联网。
- review 快照 vs baseline：`added=[] removed=[] changed=[4 个预期文件]`。

**验证结果（命令/退出码/结果已保存）**
- 构建：`python3 setup.py build_ext --inplace` → 退出码 0
- UT（本轮要求命令）：`python3 -m unittest discover -s simplejson/tests` → 退出码 0，`Ran 226 tests OK (skipped=30)`
- 纯 Python 后端：`_toggle_speedups(False)` 下 `test_decimal + test_float` → 退出码 0，`Ran 18 tests OK`
- wiring：`c_make_encoder is make_encoder`、`c_make_scanner is make_scanner` 均成立

未执行模拟编译、部署、功能测试、AB 或 CD。产物（`implementation.json`、`gate.json`、`source.json`、`changes.jsonl`、`changes.diff`、`logs/`）已更新，构建产物 `.so`/`build/` 已在快照前清理。