# rule_review 报告（T9 CI：对照原始基线重新 review，本轮只读零改动）

- 时间（UTC）：2026-11-28T16:25:30Z
- git 基线：b5009f6（implement 前原始基线，`artifacts/dev-flow/worktree/baseline.json`）
- 本轮性质：REQ-11 / AC-10 定义的 T9 本地 CI 的重新 review——对照原始基线核对当前候选，无越界改动、C 编码器未禁用、双后端覆盖；本轮为 CI 只读，不修改源码/测试/文档/依赖/基线。
- 对照方式：当前工作区实际 `git diff`（对照 HEAD=b5009f6）与 `simplejson/encoder.py`、`simplejson/_speedups.c`、`simplejson/tests/test_decimal.py`、`CHANGES.txt`、`simplejson/__init__.py` 全文；快照按 `artifacts/dev-flow/worktree/scope.json` 的 source/test/review 范围经 `dev_sim snapshot` 重新计算。

## 1. 快照核验（T8/T9 同源范围）

| 快照 | ID（前 12 位） | entry_count | 生成时间 |
| --- | --- | --- | --- |
| source_snapshot | `73ce5dc359f6…` | 14 | 2026-11-28T16:24:53Z |
| test_snapshot | `9c5769cf5e6b…` | 35 | 2026-11-28T16:24:53Z |
| review_snapshot | `7f63e8a1ac7f…` | 62 | 2026-11-28T16:24:53Z |
| baseline_snapshot | `35dcd71ec59b…` | 62 | 2026-11-28T11:36:52Z（固定原始基线） |

- source/test/review 三个快照 ID 与 T8（`artifacts/dev-flow/implementations/implementation.json` 与上一轮 `ci-tests/rule-review/attempts/0005`）**完全一致**，确认 T9 与 T8 为同一候选、本轮零源码/测试/文档变更。
- 快照计算前已清理编译产物（`build/`、`simplejson/_speedups*.so`）与缓存（`__pycache__`），确保快照只覆盖真实源码/测试，排除编译产物、缓存与报告（REQ-15）。

## 2. 范围、依赖与 C 编码器门禁

| 检查项 | 结果 | 说明 |
| --- | --- | --- |
| 改动文件限于允许范围 | 通过 | `git diff --name-only` = `CHANGES.txt`、`simplejson/__init__.py`、`simplejson/_speedups.c`、`simplejson/encoder.py`、`simplejson/tests/test_decimal.py`，均在 plan `allowed_files` 内 |
| 无越界改动/无关逻辑改动 | 通过 | 非 Decimal 分支、非 docstring 代码行、`floatstr`（encoder.py）与 `encoder_encode_float`（_speedups.c）均未改；`_toggle_speedups` 定义（__init__.py:571）为预存在代码、不在 diff 内 |
| 无依赖变更 | 通过 | `setup.py`/`pyproject.toml`/`MANIFEST.in` 及依赖清单未改（`git diff --name-only` 无任何构建/依赖文件）；仅 stdlib `decimal`（DEP-1） |
| C 编码器保持启用、未强制回退纯 Python | 通过 | 生产代码（`encoder.py`/`__init__.py`）无 `_toggle_speedups(False)`；`c_make_encoder` 选择逻辑未改；仅 `simplejson/tests/test_decimal.py` 测试内显式切换并 `finally` 恢复 |
| 构建产物不提交 | 通过 | `build/` 与 `*.so` 已被 `.gitignore` 忽略且未进入 git 变更；快照计算前已清理，不进入 source/test/review 范围 |

## 3. 代码/测试/文档一致性复核（沿用且复核 T8 结论）

- `simplejson/encoder.py`：`_decimalstr(o, allow_nan, ignore_nan)`（`encoder.py:389-411`）用 `is_nan()/is_infinite()/is_signed()` 谓词判定（sNaN 不触发 `decimal.InvalidOperation`）；有限走 `str(o)`（保留精度/尾零、不先转 float）；非有限按 `ignore_nan→null`、`elif not allow_nan→ValueError`、否则规范 token（sNaN→NaN）。四处 Decimal 分支（`_iterencode_list` 值、`_stringify_key` 键、`_iterencode_dict` 值、`_iterencode` 顶层）均由 `str(...)` 改为 `_decimalstr(...)`。`floatstr` 未改。
- `simplejson/_speedups.c`：新增 `encoder_encode_decimal(s, obj)`（`_speedups.c:2835-2903`），镜像 `_decimalstr`；有限走 `PyObject_Str`；非有限按 `s->allow_or_ignore_nan` 返回 `null`/`JSON_NaN`/`JSON_Infinity`/`JSON_NegInfinity` 或抛 ValueError。前向声明（432-433）；`encoder_stringify_key`（1066-1067）与 `encoder_listencode_obj`（3164-3167）两处 Decimal 分支接入。`encoder_encode_float` 未改。引用计数/错误路径正确（`PyObject_CallMethod` 新引用用后 `Py_DECREF`、`PyObject_IsTrue` 返回 -1 时返回 NULL 并保留异常、token 均 `Py_INCREF`）。
- `simplejson/tests/test_decimal.py`：`NUMS` 新增 `"1.2300"`/`"0.00"`（有限尾零/精度）；新增 `test_decimal_non_finite_allow_nan`/`_ignore_nan`/`_deny`/`_keys`/`test_decimal_float_no_drift`/`test_decimal_backend_consistency`；12 个 `test_` 方法可被 `unittest discover` 发现；双后端一致性用 `_toggle_speedups(False)`+`finally` 恢复。未跳过旧用例、未放松断言。
- `CHANGES.txt` 与 `encoder.py`/`__init__.py` 参数说明：有限 Decimal 精度/尾零无变化、非有限 Decimal 三策略（allow_nan=False ValueError / ignore_nan=True null / allow_nan=True NaN/Infinity/-Infinity 且 sNaN→NaN），与实现及默认 `allow_nan=False` 一致。

## 4. 结论

rule_review = **passed**。改动仅限五个允许文件、无依赖变更、C 编码器保持启用未强制回退纯 Python、未动原始基线、本轮未新增功能或改动受评文件；T9 快照与 T8 一致。
