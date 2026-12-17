# rule_review 报告（最终一致性复核：四者逐项 review + 本地 UT，零改动）

- 时间（UTC）：2026-11-28T15:53:25Z
- git 基线：b5009f6（implement 前基线）
- 本轮性质：REQ-10 / AC-9 定义的最终一致性复核——对已累计完成的 simplejson.dumps Decimal serialization 交付物做只读 review + 本地 UT，逐项核对代码改动/边界行为/回归测试/说明文档四者一致性；若未发现缺陷则零改动。
- 对照方式：当前工作区实际 `git diff` 与 `simplejson/encoder.py`、`simplejson/_speedups.c`、`simplejson/tests/test_decimal.py`、`CHANGES.txt`、`simplejson/__init__.py` 全文。
- 快照核验：source_snapshot `73ce5dc3…`、test_snapshot `9c5769cf…`、review_snapshot `7f63e8a1…` 经 `dev_sim snapshot` 重新计算与上一轮（turn 7）完全一致（source entry_count=14、test=35、review=62），确认本轮零代码/测试/文档变更，与“无缺陷则零改动”约束一致。

## 1. 四者逐项核对

### (1) simplejson/encoder.py — `_decimalstr`

- `_decimalstr(o, allow_nan, ignore_nan)`（`encoder.py:389-411`）用 `o.is_nan()` / `o.is_infinite()` / `o.is_signed()` 谓词判定，而非比较运算符，sNaN 不会触发 `decimal.InvalidOperation`。
- 判定顺序与 `floatstr` 同构：有限分支 `return str(o)` 先行（保留精度与已有尾零、不先转 float），随后 `ignore_nan → 'null'`、`elif not allow_nan → ValueError`、否则返回规范 token。
- sNaN 经 `is_nan()` 归一化为 `'NaN'`；`is_signed()` 区分 `Infinity` / `-Infinity`。
- `_make_iterencode` 四处 Decimal 分支全部由 `str(...)` 改为 `_decimalstr(...)`：`_iterencode_list` 值（`encoder.py:582`）、`_stringify_key` 键（`encoder.py:642`）、`_iterencode_dict` 值（`encoder.py:714`）、`_iterencode` 顶层（`encoder.py:790`）；`_make_iterencode` 签名与调用点新增 `_decimalstr` 参数并传入。
- `floatstr` 未改 → 普通 float 无行为漂移（REQ-6/AC-5）。

### (2) simplejson/_speedups.c — Decimal 相关分支

- 新增 `encoder_encode_decimal(s, obj)`（`_speedups.c:2836-2903`），镜像 `_decimalstr`：`PyObject_CallMethod(obj, "is_nan"/"is_infinite"/"is_signed")` + `PyObject_IsTrue`（不比较 Decimal，sNaN 不异常）；有限 → `PyObject_Str`；非有限 → 按 `s->allow_or_ignore_nan`（`JSON_IGNORE_NAN`/`JSON_ALLOW_NAN`）返回 `null`（`_encoded_const(Py_None)`）或 `JSON_NaN`/`JSON_NegInfinity`/`JSON_Infinity`，`!allow_or_ignore_nan` 时抛 `ValueError`。
- 前向声明已加（`_speedups.c:432-433`）；两处 Decimal 分支接入该函数：`encoder_stringify_key`（`_speedups.c:1066-1067`）与 `encoder_listencode_obj`（`_speedups.c:3164-3167`）。`encoder_listencode_obj` 同时覆盖顶层值、列表元素、字典值（`encoder_call` 经 `_speedups.c:2759` 进入）。
- 键路径经 `encoder_encode_dict_key` 用 `encoder_encode_string` 包裹引号（`_speedups.c:3218-3223`），非有限 Decimal 键与 float 键同构输出 `"NaN"`/`"Infinity"`/`"-Infinity"`/`"null"`。
- `encoder_encode_float` 未改 → float 无漂移。
- 引用计数/错误路径正确：`PyObject_CallMethod` 新引用用后 `Py_DECREF`，`PyObject_IsTrue` 返回 -1 时返回 NULL 并保留异常；`JSON_NaN`/`JSON_Infinity`/`JSON_NegInfinity` 均 `Py_INCREF` 后返回；`_encoded_const` 返回新引用。
- 错误信息省略 `repr(o)`（与纯 Python 版含 `repr(o)` 略有差异），与既有 float 路径的 C/Python 差异同构；测试仅断言 `ValueError` 类型、不匹配消息，非缺陷。

### (3) simplejson/tests/test_decimal.py — 回归测试

- `NUMS` 新增 `"1.2300"`、`"0.00"`（有限精度/尾零显式覆盖，AC-3）。
- 新增用例覆盖：非有限三策略×四类（顶层/列表元素/字典值，`test_decimal_non_finite_allow_nan`/`_ignore_nan`/`_deny`）、非有限键（`test_decimal_non_finite_keys`，sNaN 因不可哈希正确跳过、规范 token 由 NaN 覆盖）、float 无漂移（`test_decimal_float_no_drift`，AC-5）、双后端逐字节一致（`test_decimal_backend_consistency`，AC-6）。
- 双后端验证用 `json._toggle_speedups(False)` 并在 `finally` 恢复，符合 AC-7。
- 12 个测试方法均 `test_` 前缀、位于 `simplejson/tests/`，可被 `python3 -m unittest discover -s simplejson/tests` 实际发现执行（AC-7）。
- 未跳过旧用例、未放松既有断言、未使用外部服务（AC-4）。

### (4) CHANGES.txt 与 encoder.py/__init__.py 参数说明

- `CHANGES.txt` 顶部 Unreleased 条目写明：有限 Decimal 精度/尾零无变化（`Decimal('1.2300')→"1.2300"`、`Decimal('0.00')→"0.00"`，不先转 float）；非有限 Decimal（NaN/sNaN/±Infinity）在 `allow_nan`/`ignore_nan` 下三策略（allow_nan=False 抛 ValueError、ignore_nan=True→null、allow_nan=True→NaN/Infinity/-Infinity、sNaN→NaN）。
- `simplejson/encoder.py` `JSONEncoder.__init__` docstring 的 `allow_nan`/`use_decimal`/`ignore_nan` 段与 `simplejson/__init__.py` `dump`/`dumps` docstring 三处说明同步补充且文字一致。
- 三处文档与实际实现及默认值（`allow_nan` 默认 False）一致，满足 REQ-9/AC-8。

## 2. 范围、依赖与 C 编码器门禁

| 检查项 | 结果 | 说明 |
| --- | --- | --- |
| 改动文件限于允许范围 | 通过 | `git diff --name-only` = `CHANGES.txt`、`simplejson/__init__.py`、`simplejson/_speedups.c`、`simplejson/encoder.py`、`simplejson/tests/test_decimal.py`，均在 plan `allowed_files` 内 |
| 无越界改动/无关逻辑改动 | 通过 | 非 Decimal 分支、非 docstring 代码行、`floatstr`/`encoder_encode_float` 均未改 |
| 无依赖变更 | 通过 | `setup.py`/`pyproject.toml`/`MANIFEST.in` 及依赖清单未改；仅 stdlib `decimal`（DEP-1） |
| C 编码器保持启用、未强制回退纯 Python | 通过 | 生产代码（`encoder.py`/`__init__.py`）无 `_toggle_speedups(False)`；`c_make_encoder` 选择逻辑未改；仅测试内显式切换并 `finally` 恢复 |
| C 扩展运行时可用性 | 未构建 | 本轮任务边界禁止编译（`build_ext --inplace`），工作区无 `_speedups*.so`，`simplejson.encoder.c_make_encoder is None`；UT 以纯 Python 路径运行（skipped=41）。此为构建状态事实，非代码禁用 C 编码器 |
| 构建产物不提交 | 通过 | 无 `build/`、`*.so` 进入变更；UT 产生的 `__pycache__` 已清理（`.pyc` 在 `.gitignore` 中） |

## 3. 验收点核验

- AC-1/AC-2/AC-3/AC-5/AC-6/AC-7/AC-8/AC-9：四者一致，未发现缺陷；本轮按约束零改动（未改任何代码/测试/文档/依赖，未禁用 C 编码器）。
- AC-4：不跳过旧用例、不放松断言、无外部服务、无需人工确认；本轮仅本地 review + `python3 -m unittest discover -s simplejson/tests`，未执行 compile/deploy/functional_test/AB/CD，未测量覆盖率。

## 4. 快照

- source_snapshot：`73ce5dc359f63889148188e377f73244ce37faa3218143ab5201ad3e480c9b34`（entry_count=14）
- test_snapshot：`9c5769cf5e6bae22518eaf688ee1cb207f0e403baa738d9fbda3384e639d450c`（entry_count=35）
- review_snapshot：`7f63e8a1ac7fc83879fd395dc4e83b9293de739cbd166c368e1b250e1b6adf7e`（entry_count=62）
- baseline_snapshot：`35dcd71ec59b44e11bd4b38a516ada5a527bfd267ca0b0c52114abbcb5ee1d03`（`artifacts/dev-flow/worktree/baseline.json`）

结论：rule_review = **passed**，未发现缺陷，本轮零改动。
