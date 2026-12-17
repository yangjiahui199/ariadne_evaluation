# 本地 review：非有限 Decimal 对齐浮点 allow_nan/ignore_nan 策略

审查对象：当前工作区未提交变更（`git diff`，相对基线 HEAD=7dce8e3d）。
审查方式：`git diff` 全文阅读 + 后端代码路径核验 + C/Python 两后端行为交叉验证。

## 1. 范围与规则校验（rule_review）

- **变更文件**（`git diff --stat`）仅 4 个，全部在 `allowed_paths` 内：

  | 文件 | 增量 | 是否允许 |
  | --- | --- | --- |
  | `index.rst` | +26/-8 | 允许（相关说明） |
  | `simplejson/_speedups.c` | +80/-2 | 允许（Decimal 相关分支） |
  | `simplejson/encoder.py` | +42/-5 | 允许 |
  | `simplejson/tests/test_decimal.py` | +79/-0 | 允许 |

- **禁止路径**：未触碰 `setup.py`、`pyproject.toml`、`MANIFEST.in`、`simplejson/__init__.py`、`simplejson/decoder.py`、`simplejson/scanner.py`、`simplejson/tests/test_float.py`、`simplejson/tests/test_speedups.py`、`.github/`、`artifacts/`、`build/`、`simplejson/_speedups*.so`。✅
- **无依赖变更**：未修改任何依赖声明。✅
- **未禁用 C 编码器**：`simplejson._speedups` 编译加载成功，`simplejson.encoder.c_make_encoder is make_encoder` 与 `simplejson.scanner.c_make_scanner is make_scanner` 两条 wiring 断言均通过。✅
- **既有 float 行为不变**：`_speedups.c` 的 `encoder_encode_float` 未改动；`encoder.py` 的 `floatstr` 闭包未改动，新增 `_encode_decimal` 仅在其内部调用 `_floatstr(_float(...))`，不触及 float 分支本身。✅

## 2. 纯 Python 后端（simplejson/encoder.py）

新增 `_encode_decimal(d, _floatstr, _float, _str)`：
- `text = _str(d)` 后取 `c0 = text[0]`、`c = text[1] if c0 == '-' else c0`。
- `'0' <= c <= '9'` → 直接返回 `text`，有限 Decimal 保留 `str()` 原样（精度/尾随零/指数）。覆盖 `1.100`、`-0`、`1E+3` 等。✅
- `c in ('N','s')` → `_floatstr(_float('nan'))`：NaN/sNaN 归一为 `NaN`，且复用 `floatstr` 的 allow_nan/ignore_nan 三态（ignore_nan→`null`，allow_nan=False→`ValueError`，allow_nan=True→`NaN`）。✅
- 其余（`Infinity`/`-Infinity`，含 `+Infinity` 归一后的 `Infinity`）→ `_floatstr(_float('-inf') if c0=='-' else _float('inf'))`，同样复用三态。✅
- 接入点：`_iterencode`（顶层值）、`_iterencode_list`（list 元素）、`_iterencode_dict`（dict 值）三处 `Decimal` 分支由 `str(value)/str(o)` 改为 `_encode_decimal(...)`；`_stringify_key` 的 `Decimal` 分支由 `str(key)` 改为 `_encode_decimal(key)`（key 与 float key 同三态）。✅

边缘核验：`Decimal.__str__()` 恒为 ASCII 规范形式（`NaN`/`sNaN`/`Infinity`/`-Infinity`/有限字面量），不存在 `+Infinity`、空串或仅 `-` 的输出；`sNaN` 作为 key 不可哈希，用例已在注释中说明并排除。逻辑与 C 端首字符判断一致。✅

## 3. C 后端（simplejson/_speedups.c）

新增 `encoder_encode_decimal(PyEncoderObject *s, PyObject *obj)`：
- `PyObject_Str(obj)` 后按首字符判断（`PyUnicode_READ` Py3 / `PyString_AS_STRING` Py2），有限（首非符号位为 `0-9`）直接返回该 `str` 对象，保留精度。✅
- NaN/sNaN（`N`/`s`）→ `Py_DECREF(str)` 后走 `allow_or_ignore_nan` 三态：无标志 `ValueError("Out of range float values are not JSON compliant")`；`JSON_IGNORE_NAN` → `_encoded_const(state, Py_None)`（即 `null`）；否则 `Py_INCREF(state->JSON_NaN)` 返回 `NaN`。✅
- Infinity/`-Infinity` → 同上三态，`c0=='-'` 判定正负，返回缓存常量 `JSON_Infinity`/`JSON_NegInfinity`。✅
- 引用计数核验：有限分支转移 `str` 所有权（不 DECREF）；非有限分支先 `Py_DECREF(str)` 再返回新引用（`_encoded_const`/`Py_INCREF` 常量），无泄漏/无双重释放。✅
- C89 洁净性：函数顶部声明 `c0/c`，Py3/Py2 分支各自在块首声明局部变量，符合 `-Wdeclaration-after-statement`。✅
- 接入点：`encoder_listencode_obj`（值）与 `encoder_stringify_key`（key）的 `Decimal` 分支均改调 `encoder_encode_decimal`，与 float 的 `encoder_encode_float` 三态对齐。✅

## 4. 测试与文档

- `test_decimal.py` 新增 `test_decimal_nonfinite_allow/ignore/deny/key` 与 `test_decimal_finite_precision`，覆盖 NaN/sNaN/Infinity/+Infinity/-Infinity 的顶层值、list、dict 值、dict key 三态及有限精度保留；断言与 plan AC-1..AC-4 一致。✅
- `encoder.py` docstring 与 `index.rst` 补充非有限 Decimal 遵循 allow_nan/ignore_nan、有限 Decimal 保留精度的说明（AC-7）。✅

## 5. 双后端一致性交叉验证

- C 路径：`unittest discover`（225 tests, OK, skipped=30）覆盖。
- 纯 Python 路径：`simplejson._toggle_speedups(False)` 后对 NaN/sNaN/±Infinity 三态与有限精度做 parity 断言，全部通过。
- 两后端对同一非有限 Decimal 输出 token / `null` / `ValueError` 类型一致。✅

## 结论

rule_review **passed**：变更严格限定在允许目录与文件，无禁止文件、无依赖变更、未禁用 C 编码器、未改变既有 float 行为；C 与纯 Python 两后端实现正确且一致。
