# Rule Review：Decimal 非有限值遵循浮点策略实现（repeat-2）

- 阶段：`rule_review`
- 结论：**no_violation**（无违规）
- 基线 review 快照：`35dcd71ec59b44e11bd4b38a516ada5a527bfd267ca0b0c52114abbcb5ee1d03`（62 文件，来自 `artifacts/dev-flow/worktree/baseline.json`，git HEAD `eaca6cd Benchmark baseline`）
- 当前 review 快照：`f2decb8f7e21a3ccc455f3e64374bf21ada0d1d57dec38a19fa3bb95813dd0ce`（62 文件）
- 当前 source 快照：`63751be015d0749b51e4002e5766e2292da727b10128da601e0f209a52e2ddf4`（13 文件）
- 当前 test 快照：`508bbf6e4900a9810af045e5bd7ae1ee2b7883e46f1b8155bda458cd2aaabde4`（35 文件）
- 生成时间：2026-12-06T09:01:14Z

## 1. 变更文件清单

`git diff --name-only` 与 `dev_sim snapshot --manifest` 比对一致，本次仅有 3 个业务文件变更（+147/-7）：

| 文件 | 变更性质 | 允许性 |
| --- | --- | --- |
| `simplejson/encoder.py` | 新增 `decimalstr` 闭包 + 4 处 Decimal 分支改为调用 + `use_decimal` docstring | 允许（计划 CON-1 allowed_files） |
| `simplejson/_speedups.c` | 新增 `encoder_encode_decimal` + 键/值两处 Decimal 分支 + 前置声明/注释 | 允许（Decimal 相关分支） |
| `simplejson/tests/test_decimal.py` | 非有限 Decimal 用例（标量/嵌套/键 × 三策略） | 允许 |

review manifest 差异（baseline → current）：**0 added、0 removed、3 changed**，其余 59 个业务文件 sha256 与基线完全一致。构建产物 `build/` 与 `simplejson/_speedups.cpython-311-x86_64-linux-gnu.so` 均被 `.gitignore` 覆盖（`*.so`、`/build`），未进入 review 范围，也不提交。

manifest 差异明细（baseline_sha256 → current_sha256）：

- `simplejson/_speedups.c`：`f3fcd23d…df3f` → `ace0b8dd…af092`
- `simplejson/encoder.py`：`0358fca4…8b6d1` → `9592846f…40ffb0`
- `simplejson/tests/test_decimal.py`：`01e174c5…05f0c3` → `4b5bbd88…cdfe25`

## 2. 规则逐项核验

### 2.1 允许路径（allowed_paths_only）— 通过

计划 `constraints.allowed_files` 限定：`simplejson/encoder.py`、`simplejson/_speedups.c`、`simplejson/tests/test_decimal.py`。实际变更全部落在这三个文件内，且内容均为 Decimal 相关分支/说明，无越界改动。

### 2.2 依赖不变（no_dependency_change）— 通过

`git diff --name-only` 仅含上述 3 个文件。`setup.py`、`pyproject.toml`、`MANIFEST.in`、`conf.py` 等依赖/构建配置均未改动。新增 C 代码仅调用 CPython 公共 API（`PyObject_CallMethod` 调用 Decimal 谓词 `is_finite`/`is_nan`/`is_infinite`/`is_signed`），未引入新第三方依赖。

### 2.3 C 编码器未禁用（c_encoder_not_disabled）— 通过

diff 未改动任何 speedups 开关、`c_make_encoder` 赋值或 `_toggle_speedups` 逻辑。C 编码器保持默认启用。

### 2.4 C 扩展 wiring 保持接通（c_extension_wiring_intact）— 通过

实跑接线检查（退出码 0）：

```text
simplejson.encoder.c_make_encoder is simplejson._speedups.make_encoder  -> True
simplejson.scanner.c_make_scanner is simplejson._speedups.make_scanner  -> True
```

### 2.5 无强制回退（no_forced_python_fallback）— 通过

`_speedups.c` 新增 `encoder_encode_decimal`，`encoder_listencode_obj`（值）与 `encoder_stringify_key`（键）两处 Decimal 分支改走该函数，在 C 内原生实现非有限策略（`s->allow_or_ignore_nan` → null/token/ValueError），未将 Decimal 降级到纯 Python 路径。

### 2.6 浮点策略与无关行为不变（float_policy_unchanged）— 通过

`floatstr` 闭包（encoder.py）与 `encoder_encode_float`（_speedups.c）均未改动；非 Decimal 的字符串/数字/对象等编码路径未改动。既有浮点 `allow_nan`/`ignore_nan` 行为保持不变。

### 2.7 有限 Decimal 精度保持（finite_decimal_precision_preserved）— 通过

两个后端的有限分支仍为 `str(value)` / `PyObject_Str(obj)`（`is_finite()` 为真即直接字符串化），未改变有限 Decimal 输出。

## 3. 结论

本次变更严格限定在允许文件与 Decimal 相关分支，未改依赖、未禁用 C 编码器、未强制回退、未改浮点策略或无关行为，C 扩展 wiring 保持接通。规则 review **通过（no_violation）**。
