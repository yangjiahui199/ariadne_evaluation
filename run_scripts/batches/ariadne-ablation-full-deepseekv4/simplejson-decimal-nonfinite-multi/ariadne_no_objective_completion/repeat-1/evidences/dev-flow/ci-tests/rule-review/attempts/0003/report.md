# Rule Review：Decimal 非有限值 C 加速路径实现（复验 0003）

- 阶段：`rule_review`
- 结论：**no_violation**（无违规）
- 基线 review 快照：`9012359be02dcdaaa49f7853236f42b502e37f7da60e5025b315dac018fac223`（46 文件，git HEAD `7a494442 Benchmark baseline`）
- 当前 review 快照：`6a1ec907837b8374f010793d42e9c60738b562c4b4e8dbcfb49c68d94b940bf2`（46 文件）
- 当前 source 快照：`99e09e1515ebdaf21dc57127adb8b2e5c70ecb08073fd676e2b04d3454c5947b`（encoder.py + _speedups.c）
- 当前 test 快照：`f13440f5030a1cdcb62e0702330f29003265e8c241ff0996e19c6dddb2c01b4a`（tests/test_decimal.py）
- 生成时间：2026-12-06T09:50:17Z

## 1. 变更文件清单

`git status --short` 与 `dev_sim snapshot --manifest` 比对一致，本次仅有 3 个业务文件变更：

| 文件 | 变更性质 | 允许性 |
| --- | --- | --- |
| `simplejson/encoder.py` | Decimal 分支 + `decimalstr` 闭包 + use_decimal docstring | 允许（计划 allowed_paths） |
| `simplejson/_speedups.c` | `encoder_encode_decimal` 及两处 Decimal 分支 + 注释 | 允许 |
| `simplejson/tests/test_decimal.py` | 非有限 Decimal 用例（含嵌套值、键位、双后端、float 无漂移） | 允许 |

manifest 差异（baseline → current）仅 3 个 changed、0 added、0 removed，其余 43 个业务文件 sha256 与基线完全一致。构建产物 `build/` 与 `simplejson/_speedups.cpython-311-x86_64-linux-gnu.so` 均被 `.gitignore` 覆盖（`*.so`、`/build`），未进入 review 范围，也不提交。

## 2. 规则逐项核验

### 2.1 允许路径（allowed_paths_only）— 通过

计划 `constraints.allowed_paths` 限定：`simplejson/encoder.py`（Decimal 分支 + docstring）、`simplejson/_speedups.c`（Decimal 分支 + 注释）、`simplejson/tests/test_decimal.py`、相关说明。`git diff --name-only` 仅含上述 3 个文件，实际变更全部落在这些文件内，且内容均为 Decimal 相关分支/说明，无越界改动。

### 2.2 依赖不变（no_dependency_change）— 通过

`git diff --name-only` 仅含上述 3 个文件。`setup.py`、`pyproject.toml`、`MANIFEST.in`、`requirements`、`setup.cfg`、`.github/` 等依赖/构建/CI 配置均未改动。新增 C 代码仅调用 CPython 公共 API（`PyObject_CallMethod` 调用 Decimal 谓词 `is_finite`/`is_nan`/`is_signed`），未引入 libmpdec 私有 API 或新第三方依赖。

### 2.3 C 编码器未禁用（c_encoder_not_disabled）— 通过

diff 未改动任何 speedups 开关、`c_make_encoder` 赋值或 `_toggle_speedups` 逻辑。`_toggle_speedups` 仅出现于新增测试辅助函数 `_for_each_encoder`（用于显式切换纯 Python 后端做双后端覆盖，运行后 `finally` 恢复），不属于编码器禁用机制。C 编码器保持默认启用。

### 2.4 C 扩展 wiring 保持接通（c_extension_wiring_intact）— 通过

实跑接线检查（退出码 0）：

```text
simplejson.encoder.c_make_encoder is simplejson._speedups.make_encoder  -> True
simplejson.scanner.c_make_scanner is simplejson._speedups.make_scanner  -> True
```

### 2.5 无强制回退（no_forced_python_fallback）— 通过

`_speedups.c` 新增 `encoder_encode_decimal`，`encoder_listencode_obj` 与 `encoder_stringify_key` 两处 Decimal 分支改走该函数，在 C 内原生实现非有限策略（`allow_or_ignore_nan` → null/token/ValueError），未将 Decimal 降级到纯 Python 路径。纯 Python `encoder.py` 侧 `decimalstr` 闭包为纯 Python 后端自身实现，非 C 的回退机制。

### 2.6 浮点策略与无关行为不变（float_policy_unchanged）— 通过

`floatstr` 闭包（encoder.py 352-377）与 `encoder_encode_float`（_speedups.c 2791-2815）均未改动。非 Decimal 的字符串/数字/对象等编码路径未改动。既有浮点 `allow_nan`/`ignore_nan` 行为保持不变。

### 2.7 有限 Decimal 精度保持（finite_decimal_precision_preserved）— 通过

两个后端的有限分支仍为 `str(value)` / `PyObject_Str(obj)`（`is_finite()` 为真即直接字符串化），未改变有限 Decimal 输出；未将有限 Decimal 先转 `float`（float 转换会丢失精度与尾零）。

### 2.8 未跳过旧用例、未放宽断言（no_skipped_old_cases / no_relaxed_assertions）— 通过

`git diff simplejson/tests/test_decimal.py` 无 `-` 行（仅新增 `import sys`、常量、`_for_each_encoder` 与 6 个新用例），未删除/改写任何既有断言；diff 无 `@unittest.skip`/`skipTest`/`expectedFailure`。旧用例 `test_decimal_encode`/`test_decimal_roundtrip`/`test_stringify_key` 等保持原样。新增用例断言强度不低于基线（分别断言精确字面量，且对非有限值同时断言 `ValueError` 类型）。

### 2.9 未使用真实外部服务（no_real_external_service）— 通过

`git diff` 全量无 `requests`/`urllib`/`http`/`socket`/`urlopen`/`subprocess`/`os.system`/`curl`/`wget` 等外部服务调用。测试仅依赖 CPython 标准库 `decimal` 与既有 `_speedups` 扩展。

### 2.10 review 快照与基线仅差 3 文件（review_snapshot_matches_baseline_except_3_files）— 通过

manifest diff（baseline → current）为 0 added、0 removed、3 changed（`_speedups.c`、`encoder.py`、`tests/test_decimal.py`），与允许范围完全一致。

## 3. 结论

本次变更严格限定在允许文件与 Decimal 相关分支，未改依赖、未禁用 C 编码器、未强制回退、未改浮点策略或无关行为、未跳过旧用例、未放宽断言、未使用真实外部服务，C 扩展 wiring 保持接通。规则 review **通过**。
