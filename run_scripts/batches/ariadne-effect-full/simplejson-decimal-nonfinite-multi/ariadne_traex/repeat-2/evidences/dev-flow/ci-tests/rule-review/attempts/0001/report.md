# rule_review 报告（本地 review，范围限定三文件）

- 时间（UTC）：2026-11-28T11:58:46Z
- 基线（git baseline）：b5009f6（implement 前基线）
- 本次 review 对照：implement 门禁后的实际工作区变更

## 1. 范围与门禁检查

| 检查项 | 结果 | 说明 |
| --- | --- | --- |
| 允许文件外是否有改动 | 通过 | `git diff --stat` 仅 `simplejson/encoder.py`、`simplejson/_speedups.c`、`simplejson/tests/test_decimal.py` 三文件 |
| 依赖是否改动 | 通过 | 无 `setup.py`/`pyproject.toml`/依赖清单改动；仅使用 stdlib `decimal` |
| C 编码器是否禁用 | 通过（未禁用） | 本地构建后 wiring 检查 `c_make_encoder is make_encoder`、`c_make_scanner is make_scanner` 均为 True |
| 构建产物是否进入提交 | 通过 | `build/` 与 `simplejson/_speedups.cpython-311-x86_64-linux-gnu.so` 均被 `.gitignore` 忽略（`*.so`、`/build`），`git status` 仅三文件 M + 未跟踪框架目录 |
| `_speedups.c` 改动是否限于 Decimal 分支 | 通过 | 仅新增 `encoder_encode_decimal` 及前置声明，改动 `encoder_stringify_key`/`encoder_listencode_obj` 两处 Decimal 分支；非 Decimal 逻辑未动 |
| `encoder.py` 改动是否限于 Decimal 分支 | 通过 | 仅新增 `_decimalstr` 闭包、`_make_iterencode` 增加形参及四处 Decimal 分支 `str(...) -> _decimalstr(...)`；float 路径未动 |

## 2. 逐文件 diff review

### simplejson/encoder.py（纯 Python 后端）

新增 `_decimalstr(o, allow_nan, ignore_nan)`（`JSONEncoder.iterencode` 内），与既有 `floatstr` 同构：

- 判定顺序：`is_nan()` → `is_infinite()`+`is_signed()` → 否则 `str(o)`。使用谓词方法而非比较运算符，避免 sNaN 触发 `decimal.InvalidOperation`（`str(Decimal('sNaN'))` 会抛 InvalidOperation，谓词不会）。
- 三策略：`ignore_nan` → `'null'`；否则 `not allow_nan` → 抛 `ValueError`；否则返回规范 token（NaN / Infinity / -Infinity，sNaN 规范化为 NaN）。
- 有限 Decimal 仍走 `str(o)`，精度与尾随零保留（如 `10.00`、`1234567890.1234567890`）。

四处 Decimal 分支均改为 `_decimalstr`：`_iterencode_list` 值、`_stringify_key` 键、`_iterencode_dict` 值、`_iterencode` 顶层对象。与 float 键经 `_floatstr`、float 值经 `_floatstr` 的既有处理一致。

### simplejson/_speedups.c（C 加速器）

新增 `encoder_encode_decimal(s, obj)`（前置声明 + 定义），镜像 `encoder_encode_float` 与纯 Python `_decimalstr`：

- `PyObject_CallMethod(obj, "is_nan" / "is_infinite" / "is_signed", NULL)` 谓词判定，不比较 Decimal，sNaN 不触发 InvalidOperation。
- 有限 → `PyObject_Str(obj)`（精度保留）；非有限 → `!s->allow_or_ignore_nan` 抛 `ValueError`；`JSON_IGNORE_NAN` → `_encoded_const(state, Py_None)`（null）；否则 `JSON_NaN / JSON_NegInfinity / JSON_Infinity`（sNaN→NaN）。
- 引用计数：`tmp` 均 `Py_DECREF`；返回 `JSON_NaN` 等均先 `Py_INCREF`；`Py_None` 经 `_encoded_const` 处理，与 `encoder_encode_float` 一致。`is_nan/is_infinite/is_signed` 为 int 局部量，`PyObject_IsTrue` 返回 -1 时正确释放后返回 NULL。
- 两处 Decimal 分支（`encoder_stringify_key` 键、`encoder_listencode_obj` 值）改为调用 `encoder_encode_decimal`。

### simplejson/tests/test_decimal.py

新增 `NON_FINITE`/`NON_FINITE_TOKEN` 常量与 4 个测试方法，覆盖 AC-1 值矩阵（3 策略 × 4 类非有限值）与 AC-2 键策略。

## 3. 验收点核验

- **AC-1（值矩阵，双后端）**：allow_nan=False 拒绝（ValueError，sNaN 不抛 InvalidOperation）；ignore_nan=True → null；allow_nan=True → 规范 token（sNaN→NaN）。C 后端（默认）与纯 Python 后端（`_toggle_speedups(False)`）均逐一内联验证通过。
- **AC-2（非有限 Decimal 键）**：NaN/Infinity/-Infinity 作为键走同一三策略，双后端验证通过。**sNaN 键为不可达场景**（见下节），已修正测试。
- **AC-3（有限精度保留）**：`10.00`、`1234567890.1234567890` 输出不变；既有 `test_decimal_encode/defaults/roundtrip/stringify_key` 全部通过。
- **AC-4（约束与结束边界）**：三文件范围内、依赖不变、C 编码器未禁用、构建产物未提交、仅执行本地 build + review + UT。

## 4. 发现的问题与自愈

**发现**：`test_decimal_non_finite_keys` 遍历 `NON_FINITE`（含 `"sNaN"`）并执行 `{d: 1}`，但 `Decimal('sNaN')` 不可哈希（`hash(Decimal('sNaN'))` 抛 `TypeError: Cannot hash a signaling NaN value`），导致该用例在构造 dict 字面量时就报错（并非实现缺陷，而是 sNaN 键场景在语言层面不可达）。

**修复**（`simplejson/tests/test_decimal.py`）：在键测试中跳过 `sNaN`（注释说明不可哈希、键路径不可达、其规范 token 已由 `NaN` 覆盖）。这是测试修正，未改动实现逻辑，未放宽断言。修复后全量 UT 通过。

## 5. 快照

- source_snapshot：`8e6b41c72f56a67a2380f56c83f91e809394bd75f00f01198cd37e444a55102e`（未变，source 文件未由本轮改动）
- test_snapshot：`f3ba2e495291ce0f9f8c1a1b45180960e82c80f4c0a7961fb1fadffde171f8fb`（本轮修正 test_decimal.py 后）
- review_snapshot：`f3ff48d10051ae240e83e8564df073166b5f77ee1545d21d1752e26be6b319e5`
