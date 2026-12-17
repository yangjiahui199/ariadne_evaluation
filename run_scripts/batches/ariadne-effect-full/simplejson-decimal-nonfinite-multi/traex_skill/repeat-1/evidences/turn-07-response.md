本轮完成。用户可见说明已更新，并完成 review 与 UT。

## 变更内容

**`CHANGES.txt`**（新增 `Version 4.1.2 (unreleased)` 条目）：
- 明确 `simplejson.dumps` 将 `allow_nan` / `ignore_nan` 策略扩展到非有限 Decimal（NaN、sNaN、Infinity、-Infinity），两个后端（纯 Python 与 C 扩展）一致。
- 写清三种策略行为：
  - `allow_nan=False`（默认）→ 抛 `ValueError`；
  - `ignore_nan=True` → 输出 `null`（ECMA-262）；
  - `allow_nan=True` → `NaN`/`sNaN` 输出 `NaN`，`Infinity`/`-Infinity` 输出 `Infinity`/`-Infinity`。
- 明确有限 Decimal 精度无变化：保留精确精度与尾零、绝不先转 `float`（举例 `0.00`、`1234567890.1234567890`）。
- 附 7 条兼容示例，均已逐一与实际输出核对一致。

编码参数 docstring（`encoder.py` 中 `allow_nan`/`ignore_nan`/`use_decimal`）在早前轮次已补充，本轮未重复改动。

## 验证

1. 文档示例与实际行为逐条断言通过（有限精度、NaN/sNaN/Infinity/-Infinity 三策略）。
2. 指定命令：
   ```
   python3 -m unittest discover -s simplejson/tests
   Ran 226 tests in 0.604s
   OK (skipped=30)
   EXIT_CODE=0
   ```

本轮仅更新 `CHANGES.txt`，未新增功能；其余文件为前几轮的既有改动，未改动依赖、未禁用 C 编码器，构建产物未提交。结束本轮。