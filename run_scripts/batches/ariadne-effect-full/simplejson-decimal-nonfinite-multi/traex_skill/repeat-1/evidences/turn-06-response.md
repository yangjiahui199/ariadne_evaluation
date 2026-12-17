本轮完成。新增了可被 `unittest discover` 发现并运行的回归测试，覆盖两种编码器、三种非有限策略与有限精度。

## 变更内容（仅 `simplejson/tests/test_decimal.py`）

- 新增 `TestDecimalDumps` 类：
  - `_check()` 公共断言：
    - **有限精度**：`Decimal("0.00")`、`Decimal("10.00")`、`Decimal("1.10")`、`Decimal("1234567890.1234567890")`、`Decimal("500")` 输出与 `str(d)` 完全一致（含尾零与多位有效数字），并覆盖列表/字典嵌套，验证不先转 float。
    - **三种非有限策略**（NaN、sNaN、Infinity、-Infinity）：
      - `allow_nan=True` → `NaN` / `NaN` / `Infinity` / `-Infinity`（顶层与嵌套）；
      - `ignore_nan=True` → `null`；
      - `allow_nan=False` → `ValueError`。
  - `test_pure_python_encoder`：`json._toggle_speedups(False)` 后跑 `_check()`，`finally` 中恢复。
  - `test_c_encoder`：`@skip_if_speedups_missing` 保护，`json._toggle_speedups(True)` 后跑 `_check()`，`finally` 中恢复。
- 复用了仓库标准的 `skip_if_speedups_missing` 辅助函数；未跳过或改动任何旧用例，未放松断言，未使用外部服务。

## 验证

1. 编译：`python3 setup.py build_ext --inplace` → 退出码 0（构建目录与 `.so` 已被 gitignore，未提交）。
2. 定向回归：`python3 -m unittest simplejson.tests.test_decimal -v` → 12 个测试全部 `ok`（含新增 `test_c_encoder`、`test_pure_python_encoder`），退出码 0。
3. 指定命令：
   ```
   python3 -m unittest discover -s simplejson/tests
   Ran 226 tests in 0.524s
   OK (skipped=30)
   EXIT_CODE=0
   ```

新增测试已被 discover 实际发现并运行（用例数由 224 增至 226），两种编码器在本环境（C 扩展可用）均执行。结束本轮。