# 本地 review：Decimal 编码修复（本轮候选）

## 变更范围

`git diff --stat` 仅涉及三个允许文件，无依赖/构建配置/其他文件改动：

- `simplejson/encoder.py` (+44/-若干)：纯 Python 后端
- `simplejson/_speedups.c` (+70/-若干)：C 加速后端 Decimal 分支
- `simplejson/tests/test_decimal.py` (+162/-若干)：新增回归用例

未改 `setup.py`/`setup.cfg`/`pyproject.toml`/`requirements*` 等依赖或构建文件；`git status` 无此类修改。

## 逐项核验结论

### 1. 有限 Decimal 保留精度与已有尾零格式 — 通过
- 纯 Python：`decimalstr()` 对 `o.is_finite()` 为真走 `str(o)`，与原 `str(value)` 行为一致（保留 `Decimal('1.10')` → `'1.10'`、`Decimal('10.00')` → `'10.00'` 尾零与全精度）。
- C：`encoder_encode_decimal()` 对 `is_finite` 为真走 `PyObject_Str(obj)`，与纯 Python 一致。
- `test_decimal.py` 新增 `NUMS` 含 `"1.10"`，`test_decimal_finite_policy_neutral` 断言三种 allow_nan/ignore_nan 组合下有限 Decimal 输出恒等于 `str(d)`。

### 2. 普通 float 无行为漂移 — 通过
- `floatstr`（encoder.py）与 `encoder_encode_float`（_speedups.c）均未被改动；Decimal 分支为新增独立函数，不触碰 float 分支。
- `test_decimal_float_no_drift` 断言 `use_decimal=True/False` 下有限/非有限 float 输出一致且与 `repr(f)` / NaN/Infinity/-Infinity token 一致。

### 3. 非有限 Decimal 三态策略（两后端一致）— 通过
纯 Python `decimalstr` 与 C `encoder_encode_decimal` 对非有限值采用同一判定链（`is_finite` → 非有限则 `is_nan` → `is_signed`），完全对齐 `floatstr`/`encoder_encode_float`：

- `allow_nan=False`（默认）：抛 `ValueError`（消息前缀与 float 路径一致）。
- `ignore_nan=True`：输出 `null`（C 侧 `_encoded_const(state, Py_None)` → `JSON_s_null`）。
- `allow_nan=True`：NaN→`NaN`、sNaN→`NaN`（`is_nan()` 对 sNaN 返回 True）、+Infinity→`Infinity`、-Infinity→`-Infinity`。

覆盖位置：
- 列表/字典**嵌套值**：`encoder_listencode_obj` 的 Decimal 分支（C，line 3158）与纯 Python `_iterencode_list`/`_iterencode_dict`/`_iterencode` 三处 value 分支均改为 `_decimalstr`/`encoder_encode_decimal`。
- **字典键**：`encoder_stringify_key` Decimal 分支（C，line 1066-1068）改为 `encoder_encode_decimal`，返回值经 `encoder_encode_dict_key` 以 `kstr != key` 走 `encoder_encode_string` 引号包裹（`{"NaN": 1}`、`{"null": 1}`）；纯 Python `_stringify_key` 改为 `_decimalstr(key)`。
- sNaN 作为键：`Decimal('sNaN')` 的 `__hash__` 抛 `TypeError: Cannot hash a signaling NaN value`，无法作为字典键，仅在值位验证（与测试注释一致）。

### 4. C 扩展默认启用且正确接线、未强制回退 — 通过
- `JSONEncoder.iterencode` 仍优先 `c_make_encoder(...)`，`use_decimal`/`decimal.Decimal` 参数照旧传入；`c_make_encoder` 调用参数顺序未变。
- 接线核验：`simplejson.encoder.c_make_encoder is simplejson._speedups.make_encoder` 且 `simplejson.scanner.c_make_scanner is make_scanner`，均成立。
- `test_decimal_c_speedups_wiring` 断言 `c_make_encoder is _speedups.make_encoder` 且非 None。

### 5. C 侧内存/引用计数与 C89 — 通过（静态检查）
- 声明全部位于函数顶部，无 declaration-after-statement。
- `PyObject_CallMethod` 返回值均 `Py_DECREF`；`PyObject_IsTrue` 不接管引用；`PyObject_Str`/`_encoded_const`/`Py_INCREF(state->JSON_*)` 均返回新引用，与 `encoder_encode_float` 约定一致。
- `encoder_encode_decimal` 在文件头部已添加前置声明（line ~432），供 `encoder_stringify_key`（line 1066）与 `encoder_listencode_obj`（line 3158）调用。

## 测试证据

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `python3 setup.py build_ext --inplace` | 0 | 生成 `simplejson/_speedups.cpython-311-x86_64-linux-gnu.so` |
| `python3 -m unittest discover -s simplejson/tests` | 0 | Ran 229 tests, OK (skipped=30)，C 后端默认路径 |
| `python3 -m simplejson.tests._cibw_runner .` | 0 | Ran 464 tests, OK (skipped=73)，C + 纯 Python 双后端 |

双后端矩阵显式核验（`_toggle_speedups(False/True)`）：有限精度/尾零、float 无漂移、非有限三态、嵌套值与字典键，两后端行为完全一致；恢复后 `c_make_encoder is not None` 成立。

## 结论

rule_review 与 unit_test（本地）均通过；compile/deploy/functional_test 按本轮范围不执行（用户明确仅本地 review 与单元测试，排除模拟编译/部署/功能测试/AB/CD）。生成构建目录与 `.so` 未纳入提交。
