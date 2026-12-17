# rule_review — 本地 review 报告

- baseline: `846618cadca93299e92f67492590a20f0a06790a`（`git rev-parse HEAD`，未提交的候选实现基于该基线之上的工作区改动）
- reviewed_at: 2026-12-06T09:59:09Z
- scope: 仅本地静态 review，未执行部署/功能测试/AB/CD。

## 1. 变更范围核验（allowed_paths）

计划 `constraints.allowed_paths` 严格限定为：

- `simplejson/encoder.py`
- `simplejson/_speedups.c`
- `simplejson/tests/test_decimal.py`
- `CHANGES.txt`

`git diff --stat` 与 `git status --short` 显示 tracked 改动仅这 4 个文件：

```
M CHANGES.txt
M simplejson/_speedups.c
M simplejson/encoder.py
M simplejson/tests/test_decimal.py
```

工作区未跟踪项 `.ariadne/`、`.codex/`、`.trae/`、`artifacts/` 为流程/证据目录，不属实现改动。
**结论：改动未超出允许文件范围。** 未修改 `pyproject.toml`/`setup.py` 依赖，未新增其它源文件。

## 2. C 编码器与纯 Python 规则一致性（Decimal 非有限值）

对 `NaN / sNaN / Infinity / -Infinity`（含嵌套值与非有限键）逐项对照：

| 场景 | 纯 Python `decimalstr` (encoder.py:372) | C `encoder_encode_decimal` (_speedups.c:2835) | 结论 |
|---|---|---|---|
| 有限 Decimal | `_str(o)` | `PyObject_Str(obj)` | 一致（保留精度/尾零） |
| `is_finite()==False` 且 `allow_nan=False`(默认, ignore_nan=False) | `raise ValueError` | `PyErr_SetString(ValueError, ...)` | 一致（均抛 ValueError） |
| `ignore_nan=True` | `text='null'`（先于 allow_nan 判定，override） | `_encoded_const(state, Py_None)`→`'null'`（先于 allow 判定，override） | 一致 |
| `is_nan()`（NaN 与 sNaN） | `'NaN'` | `state->JSON_NaN`（"NaN"） | 一致（sNaN→NaN） |
| `Infinity` | `o>0` 真 → `'Infinity'` | `is_signed()` 假 → `JSON_Infinity` | 一致 |
| `-Infinity` | `o>0` 假 → `'-Infinity'` | `is_signed()` 真 → `JSON_NegInfinity` | 一致 |

关键点：

- 判定顺序差异无观测影响：Python 先算出 text 再判 ignore/allow；C 先判 `!allow_or_ignore_nan`（抛错）再判 `ignore_nan`，最后才判 NaN/符号。两种顺序在 `ignore_nan` 覆盖 `allow_nan`、`allow_nan=False` 抛错、`allow_nan=True` 返回规范 token 三种策略下输出完全一致。
- sNaN：两端均先 `is_nan()`，避免对 sNaN 做 `>`/符号运算触发 `InvalidOperation`。
- 错误消息：C 端为 `"Out of range float values are not JSON compliant"`，Python 端额外拼 `": " + repr(o)`。这是与既有 float 分支（`encoder_encode_float` 同样用裸消息、`floatstr` 拼 repr）一致的既有差异，不构成规则不一致，测试仅 `assertRaises(ValueError)`，不校验消息。
- 分支结构严格镜像既有 `encoder_encode_float`（_speedups.c:2791），常量复用同一 `state->JSON_NaN/JSON_Infinity/JSON_NegInfinity`。

## 3. 值 / 键 / 嵌套路径核对

- 值路径：C `encoder_listencode_obj`（_speedups.c:3153）Decimal 分支由 `PyObject_Str` 改为 `encoder_encode_decimal`；Python `_make_iterencode` 的 list/dict/顶层 Decimal 分支由 `str(value)` 改为 `_decimalstr(value)`。
- 键路径：C `encoder_stringify_key`（_speedups.c:1066）Decimal 分支由 `PyObject_Str` 改为 `encoder_encode_decimal`；Python `_stringify_key`（encoder.py:624）由 `str(key)` 改为 `_decimalstr(key)`。两端键后续均经 `encoder_encode_string` / `_encoder` 加引号，`ignore_nan` 键得到 `"null"` 与 Python 一致。
- 非有限键在默认 `allow_nan=False` 下两端均抛 ValueError，与既有 float 键策略一致（`test_decimal_nonfinite_key` 覆盖）。

## 4. C 扩展默认可用、未禁用/未强制回退

- encoder.py:399 仍优先 `c_make_encoder`（非 None 时走 C 路径）；未出现 `_toggle_speedups(False)`、未改 `c_make_encoder is None` 分支、未设 `USE_SPEEDUPS=False`。
- 运行期接线核验通过：

  ```
  simplejson.encoder.c_make_encoder is simplejson._speedups.make_encoder  -> True
  simplejson.scanner.c_make_scanner is simplejson._speedups.make_scanner  -> True
  ```

- C 路径（默认）与 `_toggle_speedups(False)` 纯 Python 路径的 `NaN/sNaN/Infinity/-Infinity` 三策略输出逐项一致（见 unit-test/attempts/0001 佐证脚本）。

## 5. 引用计数 / 内存正确性（encoder_encode_decimal）

- 每个 `PyObject_CallMethod` 返回的新引用均有对应 `Py_DECREF`；`PyObject_IsTrue` 返回 `<0` 时在 DECREF 后 `return NULL`；成功路径 `Py_INCREF(text)` 后返回借用常量，或 `return PyObject_Str(obj)`（新引用）。无泄漏路径。
- `get_speedups_state(s->module_ref)` 用法与 `encoder_encode_float`/`encoder_stringify_key` 一致。

## 结论

- C 编码器对 Decimal 非有限值（含 sNaN、嵌套值、非有限键）的编码规则与纯 Python 规则一致。
- C 扩展保持默认可用，未被禁用或强制回退。
- 改动未超出 `allowed_paths`，未违反 forbidden 项。
- review 通过（rule_review: passed，本地 review 范围）。
