# Rule Review：用户可见说明变更（CHANGES.txt 与 index.rst）— 复验 0004

- 阶段：`rule_review`
- 结论：**no_violation**（无违规）
- 业务根 review 基线快照：`9012359be02dcdaaa49f7853236f42b502e37f7da60e5025b315dac018fac223`（simplejson 46 文件，git HEAD `7a494442 Benchmark baseline`）
- 业务根 review 快照：`6a1ec907837b8374f010793d42e9c60738b562c4b4e8dbcfb49c68d94b940bf2`（simplejson 46 文件，与 0003 一致）
- 当前 source 快照：`99e09e1515ebdaf21dc57127adb8b2e5c70ecb08073fd676e2b04d3454c5947b`（encoder.py + _speedups.c，与 0003 一致）
- 当前 test 快照：`f13440f5030a1cdcb62e0702330f29003265e8c241ff0996e19c6dddb2c01b4a`（tests/test_decimal.py，与 0003 一致）
- docs 基线快照：`25248d8e6dfd814a0f57faf141032a51d7dc982bf1d212effd7d01d08f7f1c26`（git HEAD 的 CHANGES.txt + index.rst）
- docs 当前快照：`be1c2885939b92f2b354a1ffd73e9d2dd4897ab911b9b29613a69828491c1047`（当前 CHANGES.txt + index.rst）
- 生成时间：2026-12-06T10:22:03Z

## 1. 变更文件清单

本轮（REQ-6 / AC-11 / TODO-6）仅新增 2 个用户可见文档变更，均在计划 `allowed_paths` 的「相关说明」范围内：

| 文件 | 变更性质 | 允许性 |
| --- | --- | --- |
| `CHANGES.txt` | 顶部新增 `Unreleased` 版本条目，仅描述 Decimal serialization 新行为/边界/兼容示例 | 允许（仅 Decimal serialization 相关说明条目） |
| `index.rst` | `dumps`（Basic Usage）的 `use_decimal`/`allow_nan`/`ignore_nan` 与 `JSONEncoder` 的 `allow_nan`/`ignore_nan` 参数说明补充非有限 Decimal 策略与有限 Decimal 精度/尾零边界 | 允许（仅 use_decimal/allow_nan/ignore_nan 编码参数相关说明） |

docs manifest 差异（baseline → current）为 0 added、0 removed、2 changed（CHANGES.txt、index.rst）。业务根 `simplejson/` 的 46 文件 review 快照与 0003 完全一致（本轮未改任何业务源码/测试），确认 docs 变更未夹带任何代码改动。

`git diff --name-only` 全量仅含 5 个文件：`CHANGES.txt`、`index.rst`、`simplejson/_speedups.c`、`simplejson/encoder.py`、`simplejson/tests/test_decimal.py`，全部落在计划 `constraints.allowed_paths` 之内。构建产物 `build/` 与 `simplejson/_speedups.cpython-311-x86_64-linux-gnu.so` 均被 `.gitignore` 覆盖（`*.so`、`/build`），不提交。

## 2. 规则逐项核验

### 2.1 允许路径（allowed_paths_only）— 通过

`CHANGES.txt` 仅新增「Unreleased」条目，内容全部为 `simplejson.dumps` Decimal serialization 的新行为/边界/兼容示例，无其他版本条目、无无关功能描述。`index.rst` 的 6 处改动均位于 `dumps`（Basic Usage）与 `JSONEncoder` 类的 `use_decimal`/`allow_nan`/`ignore_nan` 参数说明段落，无其它章节/参数/API 的改动。

### 2.2 依赖不变（no_dependency_change）— 通过

`git diff --name-only` 仅含上述 5 个文件。`setup.py`、`pyproject.toml`、`MANIFEST.in`、`requirements`、`setup.cfg`、`.github/` 等依赖/构建/CI 配置均未改动，文档变更不引入任何新依赖。

### 2.3 C 编码器未禁用（c_encoder_not_disabled）— 通过

本轮仅改 CHANGES.txt 与 index.rst（纯文档）。`simplejson/encoder.py` 与 `simplejson/_speedups.c` 本轮未再改动，且与 0003 已复验通过的实现一致：`c_make_encoder` 赋值与 `_toggle_speedups` 逻辑未变，C 编码器保持默认启用。实跑 wiring 检查（退出码 0）：

```text
simplejson.encoder.c_make_encoder is simplejson._speedups.make_encoder  -> True
simplejson.scanner.c_make_scanner is simplejson._speedups.make_scanner  -> True
```

### 2.4 无新增其他功能（no_new_feature）— 通过

CHANGES.txt 与 index.rst 的改动均为对既有 Decimal serialization 行为的**说明**（描述 REQ-1/REQ-2 已实现的策略），未新增 API、参数、类、函数或任何行为承诺超出已实现范围。

### 2.5 说明与实现一致（docs_match_implementation）— 通过

逐条核对文档表述与 `encoder.py`/`_speedups.c` 实际实现：

- 「有限 Decimal 保持 `str()` 精确表示、保留尾零、`Decimal('10.00')` → `10.00`、不先转 `float`」：`encoder.py` `decimalstr` 对 `o.is_finite()` 为真直接 `return str(o)`；`_speedups.c` `encoder_encode_decimal` 对有限 Decimal 返回 `PyObject_Str(obj)`。一致。
- 「非有限 Decimal（NaN/sNaN/Infinity/-Infinity）遵循 `allow_nan`/`ignore_nan` 策略」：`allow_nan=False`（默认）抛 `ValueError`、`ignore_nan=True` 输出 `null`（覆盖 `allow_nan`）、`allow_nan=True` 输出规范 token（`sNaN`→`NaN`）。与 `decimalstr` 及 `encoder_encode_decimal` 的 `allow_or_ignore_nan` 分支一致。
- 「在 C 与纯 Python 编码器、任意嵌套深度、Decimal 字典键上一致」：`encoder_listencode_obj`/`_stringify_key` 与 `encoder_stringify_key` 均已改走各自策略函数；新增 `test_decimal_nonfinite_nested`/`test_decimal_nonfinite_keys` 已覆盖。一致。
- `sNaN` 映射为 `NaN`：`is_nan()` 对 `NaN` 与 `sNaN` 均返回真，C 端返回 interned `JSON_NaN`，Python 端返回 `'NaN'`。一致。

### 2.6 无真实外部服务（no_real_external_service）— 通过

CHANGES.txt 与 index.rst 为纯文本说明，无任何网络/外部服务调用。

## 3. 结论

本轮用户可见说明变更严格限定在计划允许的「相关说明」范围内（CHANGES.txt 仅 Decimal serialization 条目、index.rst 仅 use_decimal/allow_nan/ignore_nan 编码参数说明），未改依赖、未禁用 C 编码器、未新增其他功能，且文档表述与实现一致。规则 review **通过**。
