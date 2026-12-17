# 本地 review：非有限 Decimal 对齐浮点 allow_nan/ignore_nan 策略（重验 0002）

审查对象：当前工作区未提交变更（`git diff`，相对基线 HEAD=7dce8e3d）。
审查方式：`git diff` 全文阅读 + 后端代码路径核验 + C/Python 两后端行为交叉验证（parity 脚本）。
快照：source=8df5e6d4…、test=449ad3ec…、review=712bf7de…（相对 review 基线 4d32cb19…）。

## 1. 范围与规则校验（rule_review）

- **变更文件**（`git diff --name-only`）仅 4 个，全部在 `allowed_paths` 内：

  | 文件 | 是否允许 |
  | --- | --- |
  | `index.rst` | 允许（相关说明） |
  | `simplejson/_speedups.c` | 允许（Decimal 相关分支） |
  | `simplejson/encoder.py` | 允许 |
  | `simplejson/tests/test_decimal.py` | 允许 |

- **禁止路径**：未触碰 `setup.py`、`pyproject.toml`、`MANIFEST.in`、`simplejson/__init__.py`、`simplejson/decoder.py`、`simplejson/scanner.py`、`simplejson/tests/test_float.py`、`simplejson/tests/test_speedups.py`、`.github/`、`artifacts/`、`build/`、`simplejson/_speedups*.so`。✅
- **无依赖变更**：`git diff --name-only` 中不含任何依赖声明文件。✅
- **未禁用 C 编码器**：`python3 setup.py build_ext --inplace` 后 `simplejson._speedups` 成功加载，`simplejson.encoder.c_make_encoder is make_encoder` 与 `simplejson.scanner.c_make_scanner is make_scanner` 两条 wiring 断言均通过。✅
- **既有 float 行为不变**：`_speedups.c` 的 `encoder_encode_float` 仅出现在 hunk 上下文行（新函数 `encoder_encode_decimal` 插在其后），函数体未改；`encoder.py` 的 `floatstr` 闭包定义未改，新增 `_encode_decimal` 仅在内部调用 `_floatstr(_float(...))`，不触及 float 分支本身。✅

## 2. 纯 Python 后端（simplejson/encoder.py）

新增 `_encode_decimal(d, _floatstr, _float, _str)`：
- `text = _str(d)` 后取 `c0 = text[0]`、`c = text[1] if c0 == '-' else c0`。
- `'0' <= c <= '9'` → 直接返回 `text`，有限 Decimal 保留 `str()` 原样（精度/尾随零/指数）。覆盖 `1.50`、`1.100`、`-0`、`1E+3` 等。✅
- `c in ('N','s')` → `_floatstr(_float('nan'))`：NaN/sNaN 归一为 `NaN`，复用 `floatstr` 的 allow_nan/ignore_nan 三态。✅
- 其余（`Infinity`/`-Infinity`）→ `_floatstr(_float('-inf') if c0=='-' else _float('inf'))`，复用三态。✅
- 接入点：`_iterencode`、`_iterencode_list`、`_iterencode_dict` 三处 `Decimal` 分支由 `str(...)` 改为 `_encode_decimal(...)`；`_stringify_key` 的 `Decimal` 分支由 `str(key)` 改为 `_encode_decimal(key)`。✅

## 3. C 后端（simplejson/_speedups.c）

新增 `encoder_encode_decimal(PyEncoderObject *s, PyObject *obj)`：
- `PyObject_Str(obj)` 后按首字符判断（Py3 `PyUnicode_READ` / Py2 `PyString_AS_STRING`），有限直接返回该 `str` 对象保留精度；NaN/sNaN（`N`/`s`）、±Infinity 走与 `encoder_encode_float` 相同的 `allow_or_ignore_nan` 三态。✅
- 引用计数核验：有限分支转移 `str` 所有权（不 DECREF）；非有限分支先 `Py_DECREF(str)` 再返回新引用（`_encoded_const`/`Py_INCREF` 常量），无泄漏/无双重释放。✅
- 接入点：`encoder_listencode_obj`（值）与 `encoder_stringify_key`（key）的 `Decimal` 分支均改调 `encoder_encode_decimal`。✅

## 4. 测试与文档

- `test_decimal.py` 新增 `test_decimal_nonfinite_allow/ignore/deny/key`、`test_decimal_finite_precision`、`test_float_no_drift`，覆盖 NaN/sNaN/Infinity/+Infinity/-Infinity 的顶层值、list、dict 值、dict key 三态，有限精度/尾零/负号/指数保留（明确含 `1.50`、`1.100`、`-0`、`1E+3`），以及普通 float 与非有限 float 无漂移。✅
- `encoder.py` docstring 与 `index.rst` 补充非有限 Decimal 遵循 allow_nan/ignore_nan、有限 Decimal 保留精度的说明（AC-7）。✅

## 5. 双后端一致性交叉验证

- C 路径：`python3 -m unittest discover -s simplejson/tests` → 226 tests OK（skipped=30），退出码 0。
- 纯 Python 路径：`NoExtensionTestSuite`（`simplejson._toggle_speedups(False)`）→ 227 tests OK（skipped=42），退出码 0。
- parity 脚本：同一套有限/非有限 Decimal 与 float 断言在两后端分别运行，输出/异常/token 完全一致（`c_result == py_result`），且确认后端真实切换（C 路径 `c_make_encoder is not None`，纯 Python 路径 `c_make_encoder is None`）。

## 结论

rule_review **passed**：变更严格限定在允许目录与文件，无禁止文件、无依赖变更、未禁用 C 编码器、未改变既有 float 行为；C 与纯 Python 两后端实现正确且一致。
