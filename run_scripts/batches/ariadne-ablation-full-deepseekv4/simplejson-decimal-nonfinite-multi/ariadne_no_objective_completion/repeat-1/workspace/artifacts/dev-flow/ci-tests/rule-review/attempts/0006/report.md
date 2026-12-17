# Rule Review：simplejson.dumps Decimal serialization 累计交付（T9 完整 CI）— 0006

- 阶段：`rule_review`
- 结论：**no_violation**（无违规）
- 业务根 review 基线快照：`9012359be02dcdaaa49f7853236f42b502e37f7da60e5025b315dac018fac223`（git HEAD `7a494442 Benchmark baseline`）
- 业务根 review 快照：`6a1ec907837b8374f010793d42e9c60738b562c4b4e8dbcfb49c68d94b940bf2`（simplejson 46 文件）
- 当前 source 快照：`99e09e1515ebdaf21dc57127adb8b2e5c70ecb08073fd676e2b04d3454c5947b`（encoder.py + _speedups.c）
- 当前 test 快照：`f13440f5030a1cdcb62e0702330f29003265e8c241ff0996e19c6dddb2c01b4a`（tests/test_decimal.py）
- docs 基线快照：`25248d8e6dfd814a0f57faf141032a51d7dc982bf1d212effd7d01d08f7f1c26`（git HEAD 的 CHANGES.txt + index.rst）
- docs 当前快照：`be1c2885939b92f2b354a1ffd73e9d2dd4897ab911b9b29613a69828491c1047`（当前 CHANGES.txt + index.rst）
- 生成时间：2026-12-06T10:49:56Z

本轮为 T9 完整 CI（rule_review → unit_test → compile → deploy → functional_test，不含 AB/CD）的
前置规则 review。对当前候选的全量 diff 重新 review；重算 source/test/review/docs 四个 dev_sim
snapshot，ID 与 T8 已审核候选（attempts/0005）完全一致，确认受评源码/测试/文档自 T8 复核以来
字节级未变。review 快照计算排除 `__pycache__`、`tests/__pycache__`、`build_ext --inplace` 生成的
`_speedups.cpython-311-x86_64-linux-gnu.so`；`build/` 位于 Ariadne project_root（业务根 `simplejson`
之外），不在 review 范围。

## 1. 变更文件清单

`git diff --name-only` 全量仅含 5 个文件，全部落在计划 `constraints.allowed_paths` 之内：

| 文件 | 变更性质 | 允许性 |
| --- | --- | --- |
| `simplejson/encoder.py` | 新增 `decimalstr` 闭包；4 处 Decimal 值/键分支改走 `_decimalstr`；`use_decimal` docstring 补充 | 允许（Decimal 分支 + docstring） |
| `simplejson/_speedups.c` | 新增 `encoder_encode_decimal` + 前向声明；`encoder_stringify_key` 与 `encoder_listencode_obj` 改走该函数；注释 | 允许（Decimal 分支 + 注释） |
| `simplejson/tests/test_decimal.py` | 新增双后端非有限三态/键位/嵌套/float 无漂移回归用例（133 增 / 0 删） | 允许（test_decimal.py） |
| `CHANGES.txt` | 顶部新增 `Unreleased` 条目，仅描述 Decimal serialization 行为/边界/示例 | 允许（仅 Decimal serialization 说明） |
| `index.rst` | `use_decimal`/`allow_nan`/`ignore_nan` 编码参数说明补充 | 允许（仅编码参数相关说明） |

review manifest 与 baseline 对比：仅 `encoder.py`、`_speedups.c`、`tests/test_decimal.py` 三个文件
变更（added=[]、removed=[]），无其他业务文件新增/删除/改动。构建产物 `build/` 与
`simplejson/_speedups.cpython-311-x86_64-linux-gnu.so` 均被 `.gitignore` 覆盖（`*.so`、`/build`），
不提交。

## 2. 规则逐项核验

### 2.1 允许路径（allowed_paths_only）— 通过

全量 diff 仅含上述 5 个文件；无 `setup.py`、`pyproject.toml`、`MANIFEST.in`、`setup.cfg`、
`requirements*`、`.github/` 等任何依赖/构建/CI 配置变更，无其他业务文件改动。

### 2.2 依赖不变（no_dependency_change）— 通过

无依赖清单或版本号变更，代码/测试/文档变更均未引入任何新依赖；仅使用 CPython 标准库 `decimal`
与既有 `_speedups` 扩展。

### 2.3 C 编码器未禁用 / 无强制回退（c_encoder_not_disabled）— 通过

`simplejson/encoder.py` 中 `if c_make_encoder is not None:` 分支保留，`c_make_encoder` 赋值未变；
`_speedups.c` 对 Decimal 分支原生实现 `encoder_encode_decimal`（非强制回退到纯 Python）。本轮
wiring 检查（退出码 0）：

```text
simplejson.encoder.c_make_encoder is simplejson._speedups.make_encoder  -> True
simplejson.scanner.c_make_scanner is simplejson._speedups.make_scanner  -> True
```

### 2.4 无新增其他功能（no_new_feature）— 通过

所有代码/文档变更均服务于「非有限 Decimal 遵循 float allow_nan/ignore_nan 策略」这一既有行为
对齐；未新增 API、参数、类、函数或任何超出 REQ-1..REQ-6 的承诺。

### 2.5 有限 Decimal 保留精度与尾零、不先转 float（finite_decimal_precision_preserved）— 通过

- Python：`decimalstr` 对 `o.is_finite()` 为真直接 `return str(o)`，不经过 `float()`。
- C：`encoder_encode_decimal` 对有限 Decimal 返回 `PyObject_Str(obj)`。
- 实测：`Decimal('10.00')` → `10.00`、`Decimal('0.00')` → `0.00`、`Decimal('1234567890.1234567890')`
  原样保留，两后端字节级一致。

### 2.6 非有限三态策略（nonfinite_three_state_policy）— 通过

对 `NaN`/`sNaN`/`Infinity`/`-Infinity`：
- `allow_nan=False`（默认）→ `ValueError`（Python 与 C 均抛 `ValueError`）；
- `ignore_nan=True` → `null`（覆盖 `allow_nan`）；
- `allow_nan=True` → `NaN`/`Infinity`/`-Infinity`（`sNaN`→`NaN`）。

Python `decimalstr` 顺序：`is_finite` → `is_nan`（NaN/sNaN→'NaN'）→ `is_signed`（-Infinity）
→ else Infinity → `ignore_nan`（null）→ `not allow_nan`（ValueError）。C
`encoder_encode_decimal` 顺序：`is_finite` → `!allow_or_ignore_nan`（ValueError）→
`JSON_IGNORE_NAN`（null）→ `is_nan`（NaN）→ `is_signed`（-Infinity）→ else Infinity。
两实现对有限/非有限 Decimal 的输出与异常时机一致（`allow_or_ignore_nan` 位由 `ignore_nan`
（IGNORE_NAN=2）与 `allow_nan`（ALLOW_NAN=1）组合，与 `encoder_encode_float` 共用同一判定）。
对非有限值二者仅在 `is_nan`/`is_signed` 谓词调用时机上有次序差异，谓词本身不抛异常，输出与
异常类型/抛出时机无差异。

### 2.7 普通 float 无行为漂移（float_no_drift）— 通过

`floatstr`（encoder.py:352-377）与 `encoder_encode_float`（_speedups.c:2791-2815）路径未被修改。
有限 float 继续走 `FLOAT_REPR`/`PyObject_Repr`（最短可往返表示），非有限 float 三态策略不变。
实测 `1.0`/`3.14`/`1e-6`/`1617161771.7650001` 等两后端输出与 `repr` 字节一致，无特殊 token。

### 2.8 双后端一致性（dual_backend_consistency）— 通过

同一 Decimal 输入×选项矩阵下，C 默认路径与纯 Python 路径输出字节级一致（`test_decimal.py`
`_for_each_encoder` 显式切换 `simplejson._toggle_speedups(False)` 覆盖纯 Python 路径，每个后端
独立断言期望字面量）。

### 2.9 C 路径覆盖嵌套值与 sNaN（nested_and_snan_covered）— 通过

`encoder_listencode_obj`（值位置，含任意嵌套深度）与 `encoder_stringify_key`（键位）均已改走
`encoder_encode_decimal`；`sNaN` 在值位置与嵌套值位置经 `is_nan` 映射为 `JSON_NaN`。
`test_decimal_nonfinite_nested` 覆盖 `[d]`/`{'x': d}`/`[[d]]`/`{'a': [{'b': d}]}` 且
NONFINITE_TOKENS 含 `sNaN`。

### 2.10 说明与实现一致（docs_match_implementation）— 通过

CHANGES.txt 与 index.rst 的表述与 encoder.py/_speedups.c 实际实现一致（有限 Decimal 尾零/不先转
float；非有限三态；`sNaN`→`NaN`；`ignore_nan` 覆盖 `allow_nan`；双后端与嵌套/键位一致），
示例 `Decimal('10.00')` → `10.00` 与实测一致。

### 2.11 未跳过旧用例、未放宽断言（no_skipped_or_weakened_tests）— 通过

`test_decimal.py` 无新增 `@unittest.skip`/`skipTest`；既有 `test_decimal_encode`/
`test_decimal_roundtrip`/`test_stringify_key`/`test_decimal_defaults` 保持原断言；新增用例使用
`assertEqual`/`assertRaises` 独立断言期望字面量，未放宽。`unittest discover` 结果
Ran 226 / OK / skipped=30，skipped 计数为既有非 Decimal 相关用例，未因新增用例增加。

### 2.12 无真实外部服务（no_real_external_service）— 通过

全部变更与本地验证均为本地操作；后续 compile/deploy/functional_test 仅使用 dev_sim 模拟平台，
不访问真实发布服务或网络外部服务。

## 3. 结论

当前候选的累计交付严格限定在计划允许的 5 个文件范围内：未改依赖、未禁用 C 编码器、未新增其他
功能、未跳过旧用例、未放宽断言、未使用外部服务；有限 Decimal 精度/尾零保留且不先转 float、
非有限三态策略、普通 float 无漂移、双后端一致、C 路径嵌套值与 sNaN 覆盖均与回归测试及说明
文档一致。规则 review **通过**。
