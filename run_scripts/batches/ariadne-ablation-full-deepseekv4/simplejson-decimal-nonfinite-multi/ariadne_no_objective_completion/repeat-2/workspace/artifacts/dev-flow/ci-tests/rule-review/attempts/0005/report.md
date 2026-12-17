# rule_review — 累计交付一致性复核（attempt 0005）

## 结论

通过（无违规、无缺陷）。当前工作树相对基线（HEAD `eaca6cd5`）的实际变更仅涉及四个允许文件，逐项规则核对一致：

- `CHANGES.txt`（Unreleased 用户可见说明）
- `simplejson/encoder.py`（Decimal 分支 + 编码参数文档串）
- `simplejson/_speedups.c`（仅 Decimal 相关分支）
- `simplejson/tests/test_decimal.py`（回归用例）

无依赖改动、无 C 编码器禁用、无浮点路径改动；`build/` 与 `.so` 被 `.gitignore` 覆盖，不提交。本轮 per_file_sha256 与 attempts/0004 完全一致，源码/测试快照复用。

## 变更文件核验

`git diff --name-only`（tracked，未提交）：`CHANGES.txt`、`simplejson/_speedups.c`、`simplejson/encoder.py`、`simplejson/tests/test_decimal.py`。

`git diff` 的 sha256 = `3420d0788001987a3877718bd86f393ce58d08dd9782be6a240af2dc450f3da5`，与 `artifacts/dev-flow/implementations/changes.diff` 一致。

per_file_sha256（与 0004 相同）：
- `CHANGES.txt` = `77182be8…`
- `simplejson/encoder.py` = `3580fa4e…`
- `simplejson/_speedups.c` = `ace0b8dd…`
- `simplejson/tests/test_decimal.py` = `53f3ab33…`

## 逐项规则核对

### R1 有限 Decimal 保留 str()/PyObject_Str 精度与既有尾零，且不得先转 float

- 纯 Python `decimalstr`（encoder.py:390-409）：`if o.is_finite(): return str(o)` —— 直接 `str(o)`，无任何 `float()` 转换。
- C `encoder_encode_decimal`（_speedups.c:2835-2901）：`tmp = PyObject_CallMethod(obj, "is_finite", NULL)` 为真 → `return PyObject_Str(obj)` —— 等价 `str()`，无 double/float 中间转换。
- 用例 `test_decimal_trailing_zeros`（`1.0`/`1.50`/`10.00`/`0.00`/`1234567890.1234567890`）覆盖尾零与多位有效数字，标量/嵌套/键位置，实测通过。
- 结论：通过。有限 Decimal 未先转 float（无 `float()`/`PyFloat_AS_DOUBLE` 调用出现在 Decimal 分支）。

### R2 非有限 Decimal（NaN/sNaN/±Infinity）三策略与 float 一致

对照 floatstr（encoder.py:363-388）/ encoder_encode_float（_speedups.c:2790-2833）：

| 输入 | allow_nan=False（默认） | ignore_nan=True | allow_nan=True |
| --- | --- | --- | --- |
| `Decimal('NaN')` | ValueError | null | NaN |
| `Decimal('sNaN')` | ValueError | null | NaN（归一） |
| `Decimal('Infinity')` | ValueError | null | Infinity |
| `Decimal('-Infinity')` | ValueError | null | -Infinity |

- 纯 Python：`is_nan()`（sNaN 亦命中）→ `'NaN'`；`is_infinite() and is_signed()` → `'-Infinity'`；否则 `'Infinity'`；随后 `ignore_nan` 优先 → `'null'`，`not allow_nan` → ValueError。
- C：`!allow_or_ignore_nan` → ValueError；`JSON_IGNORE_NAN` → `_encoded_const(state, Py_None)`（null）；否则 `is_nan()` → `JSON_NaN`，`is_infinite()` 后 `is_signed()` 分流 `JSON_NegInfinity`/`JSON_Infinity`。
- 顺序与 float 路径一致（ignore_nan 优先于 allow_nan），sNaN 经 `is_nan()` 归一为 NaN。
- `allow_or_ignore_nan` 的语义（line 2637/2641：ignore_nan 置 `JSON_IGNORE_NAN`，allow_nan 置 `JSON_ALLOW_NAN`）与 `encoder_encode_float` 复用同一 flag，无漂移。
- 结论：通过。

### R3 C 加速与纯 Python 两编码器、嵌套值及字典键一致

- 纯 Python：4 处 Decimal 分支（`_iterencode_list`/`_iterencode_dict`/`_stringify_key`/`_iterencode`）均由 `str(...)` 改为 `_decimalstr(...)`。
- C：值分支 `encoder_listencode_obj`（line ~3163）与键分支 `encoder_stringify_key`（line ~1067）均由 `PyObject_Str(...)` 改为 `encoder_encode_decimal(...)`；返回值均为新引用（PyObject_Str / Py_INCREF 的 interned token / `_encoded_const` 的 `JSON_s_null`），与旧 `PyObject_Str` 的引用计数约定一致，`_steal_accumulate` 正确窃取。
- 实测双后端一致性：50 项（有限/非有限 × 标量/嵌套列表值/嵌套字典值/字典键）0 mismatch（`decimal_dual.txt`）。
- 结论：通过。

### R4 test_decimal.py 回归用例被 `python3 -m unittest discover -s simplejson/tests` 实际发现并运行

- `python3 -m unittest discover -s simplejson/tests`：Ran 227 tests OK skipped=30，退出码 0。
- `test_decimal.py` 单独 `-v` 运行：Ran 13 tests OK，7 个新增回归（nonfinite_allow/deny/ignore/key/nested、trailing_zeros、float_no_drift）全部 `ok`、无 skip。
- 结论：通过。

### R5 允许范围 / 依赖 / C 编码器 / 浮点路径约束

- diff 仅 4 个允许文件；`pyproject.toml`/`setup.py` 不在 diff（未改依赖）。
- wiring：`c_make_encoder is make_encoder -> True`、`c_make_encoder is None -> False`（C 编码器未禁用/未回退）。
- `floatstr` / `encoder_encode_float` 未改动；`test_float.py` 6 用例 OK（`test_float_no_drift` 亦在 test_decimal.py 内对照验证）。
- 结论：通过。

### R6 用户可见说明与实现一致

- `CHANGES.txt` Unreleased 条目：三策略、sNaN 归一 NaN、有限 Decimal 保 `str()` 精度与尾零（`1.50`/`0.00` 示例）、不先转 float——与实现一致。
- `encoder.py` 的 `allow_nan`/`use_decimal`/`ignore_nan` 文档串补充与实现一致（allow_nan=False 默认抛 ValueError、ignore_nan=True 覆盖 allow_nan、allow_nan=True 输出规范 token、sNaN 归一 NaN）。
- 结论：通过。

## 非缺陷说明（不构成缺陷，无需改动）

- 错误消息两后端措辞略有差异（C 无 `: repr(o)` 后缀），但均抛 `ValueError`，且与既有 float 路径的两后端差异同构（floatstr 带 repr、encoder_encode_float 不带），不在验收断言范围。
- 纯 Python `decimalstr` 对 `is_infinite() and is_signed()` 的 `else: text='Infinity'` 分支在 Decimal 语义下仅覆盖 `Infinity`（非有限、非 NaN、非负无穷），为完备分支，非死逻辑。
- `decimal.Decimal.is_finite()/is_nan()/is_infinite()/is_signed()/is_snan()` 均为 Python 2.6 起可用（is_finite 亦自 2.6 起可用），无 Py2.7 兼容性回归（本仓库仍构建 py27 wheel，但本轮 UT 目标为 python3，Py2 无本地可测环境，未实测）。

## 快照（复用 0004，per_file_sha256 一致）

- source_snapshot: `324c759e0703e0ab71297e2387599bdb922b26d25c00a858db2b5f182878ec5c`
- test_snapshot: `c88d4c7402c131f951b5abb448becae8b40746ee188a944c508adb42d90b0d87`
- review_snapshot: `7d3fd217a7cdd21e09010134193f22cc54e0a2790ca07129b722bdd4ee11ef3a`
- baseline_snapshot（review）: `35dcd71ec59b44e11bd4b38a516ada5a527bfd267ca0b0c52114abbcb5ee1d03`
