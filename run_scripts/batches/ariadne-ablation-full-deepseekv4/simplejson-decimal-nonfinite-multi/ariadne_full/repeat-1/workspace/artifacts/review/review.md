# Decimal 序列化累计交付 — CI 收尾复核 Review

本轮为复核（CI 收尾）：只做本地规则 review 与单元测试，不新增功能或改动。结论：
**未发现缺陷**，改动范围、边界行为、回归测试、说明文档四者一致。

范围：`simplejson/encoder.py`（纯 Python 编码器）、`simplejson/_speedups.c`（C 编码器
Decimal 分支）、`simplejson/tests/test_decimal.py`（回归）、`CHANGES.txt` / `index.rst`
/ `simplejson/__init__.py`（use_decimal 参数说明与 docstring）。
Python 3.11.2；C 扩展 `.so`（16:22）晚于 `_speedups.c`（15:15），接线正确
（`simplejson.encoder.c_make_encoder is _speedups.make_encoder` 且非 None）。

## 1. 代码改动逐项核对

### encoder.py（纯 Python 后端）
- 新增 `decimalstr(o, allow_nan, ignore_nan)` 闭包（`encoder.py:380`）：`is_finite()` 为真
  直接 `str(o)`（保留全精度与已有尾零，**不先转 float**）；非有限按
  `is_nan()`（sNaN 归 NaN）→ `'NaN'`、`is_signed()` → `'-Infinity'`、否则 `'Infinity'`，
  随后套用与 `floatstr` 一致的三态策略（`ignore_nan`→`'null'`，
  `not allow_nan`→`ValueError`）。判定链顺序 `is_finite → is_nan → is_signed` 正确：
  sNaN 与 NaN 均被 `is_nan()` 命中归 `NaN`，`-Infinity` 命中 `is_signed()`，`+Infinity`
  落入 else 分支。
- `_make_iterencode` 新增形参 `_decimalstr`（`encoder.py:470`），四处 Decimal 分支全部
  由 `str(...)` 改为 `_decimalstr(...)`：`_iterencode_list` 值（`:573`）、
  `_stringify_key` 键（`:633`）、`_iterencode_dict` 值（`:705`）、`_iterencode` 顶层
  （`:781`）。`floatstr` 与 float 分支**未改动**（普通 float 无漂移的保证）。

### _speedups.c（C 后端）
- 新增 `encoder_encode_decimal()`（`_speedups.c:2836`），前向声明补在 `:431`。
  判定链与纯 Python 完全一致：`is_finite` → 非有限则 `!allow_or_ignore_nan` 抛
  `ValueError` / `JSON_IGNORE_NAN` 返回 `_encoded_const(Py_None)`（即 `"null"`）
  → `is_nan`→`JSON_NaN` → `is_signed`→`JSON_NegInfinity` → 否则 `JSON_Infinity`；
  有限走 `PyObject_Str`。
- 两处 Decimal 分支改为调用该函数：`encoder_stringify_key`（`:1067`，键位）与
  `encoder_listencode_obj`（`:3158`，值位）。
- 引用的 `state->JSON_NaN/JSON_Infinity/JSON_NegInfinity/JSON_s_null`、
  `JSON_ALLOW_NAN`(1)/`JSON_IGNORE_NAN`(2) 位域、`s->allow_or_ignore_nan` 均为既有
  符号，语义与 `encoder_encode_float` 一致（0=拒绝、含 IGNORE 位=null、仅 ALLOW 位=token）。
- 与 float 路径对比（`encoder_encode_float` `:2790`）：策略分支顺序一致，错误信息
  `"Out of range float values are not JSON compliant"` 与 C float 分支一致，与纯 Python
  `floatstr`/`decimalstr`（带 `repr(o)`）的差异仅在于是否附取值，属两后端既有差异，
  非本次引入。

## 2. 边界行为核对（均通过）

| 边界 | 纯 Python | C | 结论 |
|---|---|---|---|
| 有限 Decimal 精度无变化、保留尾零、不先转 float | `str(o)` | `PyObject_Str` | 一致，未转 float |
| `Decimal('0.00')` / `Decimal('1.10')` | `0.00` / `1.10` | `0.00` / `1.10` | 保留精度与尾零 |
| NaN / sNaN，allow_nan=False（默认） | ValueError | ValueError | 一致 |
| NaN / sNaN / Inf / -Inf，ignore_nan=True | `null` | `null` | ignore 覆盖 allow |
| allow_nan=True：NaN/sNaN→`NaN`、Inf→`Infinity`、-Inf→`-Infinity` | 一致 | 一致 | sNaN→NaN |
| 嵌套 list/dict 值位 | 一致 | 一致 | 一致 |
| 非有限 Decimal 作 dict 键（NaN/Inf/-Inf） | 一致 | 一致 | 一致；sNaN 无法作键（`hash` 抛 TypeError），仅值位覆盖 |
| 普通 float（有限/非有限）无漂移，`use_decimal` 真/假一致 | 一致 | 一致 | float 分支未改动 |

`ignore_nan` 与 `allow_nan` 优先级：纯 Python `if ignore_nan: null elif not allow_nan:
raise` 与 C `if (!allow_or_ignore_nan) raise; if (allow_or_ignore_nan & IGNORE) null`
等价（IGNORE 位优先）。两后端在值位/嵌套值位/键位字节级一致。

## 3. 回归测试与文档一致性

- `test_decimal.py`：原 6 个用例全部保留，新增 9 个用例（nonfinite_allow/ignore/deny/key、
  finite_policy_neutral、float_no_drift、nonfinite_nested、c_speedups_wiring、
  pure_python_backend），合计 15 个 Decimal 用例。verbose 运行确认 15 个全部 `ok`、无一 skip。
  `test_decimal_c_speedups_wiring` 断言 `c_make_encoder is _speedups.make_encoder`
  且 `Decimal('1.00')`→`'1.00'`（C 编码器未被禁用、默认仍走 C 路径）；
  `test_decimal_pure_python_backend` 通过 `_toggle_speedups(False)` 显式覆盖纯 Python
  后端并在 `finally` 恢复接线。
- 文档（`CHANGES.txt` Unreleased 条目、`index.rst` use_decimal 说明、`simplejson/__init__.py`
  的 dump/dumps docstring、`encoder.py` 的 `JSONEncoder.use_decimal` docstring）如实覆盖：
  有限 Decimal 精度无变化、不先转 float、保留尾零（`0.00`→`0.00`、`1.10`→`1.10`）；
  非有限三态（allow_nan=False 抛 ValueError、ignore_nan=True→null、allow_nan=True→
  `NaN`/`Infinity`/`-Infinity` 且 sNaN→NaN）；两后端值/嵌套值/键位一致；普通 float 不受影响。
  实现与文档一致。

## 4. 改动范围核对

- 仅 6 个文件变更：`CHANGES.txt`、`index.rst`、`simplejson/__init__.py`、
  `simplejson/encoder.py`、`simplejson/_speedups.c`、`simplejson/tests/test_decimal.py`，
  全部在允许范围内；未改动依赖（无 setup.py / pyproject / requirements 变更）、
  未禁用 C 编码器（生产默认路径仍接 `c_make_encoder`）。
- 未跟踪目录 `.ariadne/`、`.codex/`、`.trae/`、`artifacts/` 为工作流产物，非源码改动。

## 5. 单元测试结果（本轮实际执行）

命令：`python3 -m unittest discover -s simplejson/tests`
退出码：`0`。结果：`Ran 229 tests in 0.577s` → `OK (skipped=30)`。
30 个 skip 均为其它文件的既有条件 skip，不含任何 Decimal 用例。

## 6. 发现与备注

- **无缺陷，本轮未新增功能或改动。**
- 前一轮留下的 Py2 待验证备注已复核消解：`Decimal.is_finite()/is_nan()/is_signed()`
  三个谓词在本机可读到的 Python 2.7 lib-python `decimal.py`
  （`/opt/tiger/ss_lib/pypy2.3.1/lib-python/2.7/decimal.py:3015/3027/3043` 等）中均存在，
  属 2.6+ 就有的标准 API，故 Py2.7 纯 Python 路径不会因缺失这些方法回归；C 路径通过
  `PyObject_CallMethod` 调用同名方法，同样可用。按 AGENTS.md，Py2 仍无法在本机运行时
  验证，但 paper-review 未见回归风险。
