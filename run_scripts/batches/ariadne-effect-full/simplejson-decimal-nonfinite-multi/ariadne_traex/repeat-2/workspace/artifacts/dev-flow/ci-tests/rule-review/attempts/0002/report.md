# rule_review 报告（本地 review，本轮 ci_test 重验，范围限定三文件）

- 时间（UTC）：2026-11-28T13:48:18Z
- git 基线：b5009f6（implement 前基线）
- 本次 review 对照：当前工作区实际变更（git diff）

## 1. 范围与门禁检查

| 检查项 | 结果 | 说明 |
| --- | --- | --- |
| 允许文件外是否有改动 | 通过 | `git diff --name-only` 仅 `simplejson/encoder.py`、`simplejson/_speedups.c`、`simplejson/tests/test_decimal.py` 三文件 |
| 依赖是否改动 | 通过 | 无 `setup.py`/`pyproject.toml`/依赖清单改动；仅使用 stdlib `decimal` |
| C 编码器是否禁用 | 通过（未禁用） | 本地构建后 wiring 检查 `c_make_encoder is make_encoder`、`c_make_scanner is make_scanner` 均为 True |
| 构建产物是否进入提交 | 通过 | `build/` 与 `simplejson/_speedups.cpython-311-x86_64-linux-gnu.so` 被 `.gitignore`（`*.so`、`/build`）忽略，`git status` 仅三文件 M + 未跟踪框架目录（`.ariadne/` `.codex/` `.trae/` `artifacts/`） |
| `_speedups.c` 改动是否限于 Decimal 分支 | 通过 | 仅新增 `encoder_encode_decimal` 及前置声明，改动 `encoder_stringify_key`/`encoder_listencode_obj` 两处 Decimal 分支；`encoder_encode_float` 与非 Decimal 逻辑未动 |
| `encoder.py` 改动是否限于 Decimal 分支 | 通过 | 仅新增 `_decimalstr` 闭包、`_make_iterencode` 增加形参及四处 Decimal 分支 `str(...) -> _decimalstr(...)`；`floatstr` 与 float 分支未动 |

## 2. 逐文件 diff review

### simplejson/encoder.py（纯 Python 后端）

新增 `_decimalstr(o, allow_nan, ignore_nan)`（`JSONEncoder.iterencode` 内），与既有 `floatstr` 同构：

- 判定顺序：`o.is_nan()` → `o.is_infinite()`+`o.is_signed()` → 否则 `str(o)`。使用谓词方法而非比较运算符，避免 sNaN 触发 `decimal.InvalidOperation`。
- 三策略：`ignore_nan` → `'null'`；否则 `not allow_nan` → 抛 `ValueError`；否则返回规范 token（NaN / Infinity / -Infinity，sNaN 规范化为 NaN）。
- 有限 Decimal 仍走 `str(o)`，精度与尾随零保留（`10.00`、`1234567890.1234567890`、`1.2300`）。

四处 Decimal 分支均改为 `_decimalstr`：`_iterencode_list` 值、`_stringify_key` 键、`_iterencode_dict` 值、`_iterencode` 顶层对象。与 float 键经 `_floatstr`、float 值经 `_floatstr` 的既有处理一致。

### simplejson/_speedups.c（C 加速器）

新增 `encoder_encode_decimal(s, obj)`（前置声明 + 定义，2835-2903 行），镜像 `encoder_encode_float` 与纯 Python `_decimalstr`：

- `PyObject_CallMethod(obj, "is_nan" / "is_infinite" / "is_signed", NULL)` 谓词判定，不比较 Decimal，sNaN 不触发 `decimal.InvalidOperation`（`is_signed` 仅在 `!is_nan && is_infinite` 时调用，sNaN 不会走到）。
- 有限 → `PyObject_Str(obj)`（精度保留）；非有限 → `!s->allow_or_ignore_nan` 抛 `ValueError`；`JSON_IGNORE_NAN` → `_encoded_const(state, Py_None)`（null）；否则 `JSON_NaN / JSON_NegInfinity / JSON_Infinity`（sNaN→NaN）。
- 引用计数：`tmp` 均 `Py_DECREF`；返回 `JSON_NaN` 等均先 `Py_INCREF`；`Py_None` 经 `_encoded_const` 处理，与 `encoder_encode_float` 一致。`PyObject_IsTrue` 返回 -1 时正确释放后返回 NULL。
- 两处 Decimal 分支（`encoder_stringify_key` 键、`encoder_listencode_obj` 值）改为调用 `encoder_encode_decimal`。

### simplejson/tests/test_decimal.py

新增 `NON_FINITE`/`NON_FINITE_TOKEN` 常量与 6 个测试方法：`test_decimal_non_finite_allow_nan`（S3）、`test_decimal_non_finite_ignore_nan`（S2）、`test_decimal_non_finite_deny`（S1）、`test_decimal_non_finite_keys`（键策略）、`test_decimal_float_no_drift`（float 无漂移）、`test_decimal_backend_consistency`（C/纯 Python 逐字节一致）。`NUMS` 加入尾零用例 `'1.2300'`。

## 3. 验收点核验

- **AC-1（值矩阵，双后端）**：allow_nan=False 拒绝（ValueError，sNaN 不抛 InvalidOperation）；ignore_nan=True → null；allow_nan=True → 规范 token（sNaN→NaN）。C 后端（默认）与纯 Python 后端（`_toggle_speedups(False)`）均逐一内联验证通过。
- **AC-2（非有限 Decimal 键）**：NaN/Infinity/-Infinity 作为键走同一三策略，双后端验证通过；sNaN 键为不可达场景（`Decimal('sNaN')` 不可哈希），测试中跳过并注释说明。
- **AC-3（有限精度保留）**：`1.0`/`10.00`/`1.1`/`1.2300`/`1234567890.1234567890`/`500` 输出不变。
- **AC-5（float 无漂移）**：`floatstr` 与 `encoder_encode_float` 未触碰，有限与非有限 float 三策略输出与修复前一致。
- **AC-6（双后端一致）**：C 与纯 Python 对有限 Decimal（含尾零）、非有限 Decimal（三策略×四类，含嵌套值与键）、普通 float 输出逐字节一致。

## 4. 快照

- source_snapshot：`8e6b41c72f56a67a2380f56c83f91e809394bd75f00f01198cd37e444a55102e`（14 entries，与 implement 产物一致，本轮重算核验未变）
- test_snapshot：`b056e0302d6ebcc8cb98da5962f26dc14337d6fb68d46fe999c2a0c3bffb0d44`（35 entries）
- review_snapshot：`799d528c523e5ae83c856494600ac61ca21cc448241aa235a60a3c5c57dca0a9`（62 entries）
- baseline_snapshot：`35dcd71ec59b44e11bd4b38a516ada5a527bfd267ca0b0c52114abbcb5ee1d03`（`artifacts/dev-flow/worktree/baseline.json`）
