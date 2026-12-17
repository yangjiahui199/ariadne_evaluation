# rule_review — 当前候选变更本地 review（第 2 轮重验）

## 结论

**passed** — 变更全部落在需求计划允许范围内，未修改依赖，未禁用 C 编码器，测试覆盖三种非有限值策略（allow_nan=False / ignore_nan=True / allow_nan=True）与有限精度/尾零格式，且双编码器路径行为一致。

## 变更范围核对（约束 C1）

`git diff --name-only` 实际改动仅 4 个文件，全部在需求计划 `约束 C1` 允许范围内：

| 文件 | 允许？ | 说明 |
| --- | --- | --- |
| `simplejson/encoder.py` | 是 | 仅 Decimal 相关分支（4 处值/键分支 + `decimalstr` + `_make_iterencode` 形参） |
| `simplejson/_speedups.c` | 是 | 仅 Decimal 相关分支（值分支 `encoder_listencode_obj`、键分支 `encoder_stringify_key` + `encoder_encode_decimal` + 前向声明） |
| `simplejson/tests/test_decimal.py` | 是 | 新增非有限 Decimal / 有限精度 / 尾零 / float 无漂移测试 |
| `CHANGES.txt` | 是 | Unreleased 段说明 |

未触及任何允许范围之外的文件。`git status --porcelain` 仅显示上述 4 个已跟踪文件 + 未跟踪的框架/产物目录（`.ariadne/`、`.codex/`、`.trae/`、`artifacts/`）。

## 依赖核对（约束 C2）

`setup.py`、`pyproject.toml` 均存在且**未出现在 diff 中**。未修改任何依赖或构建配置。

## C 编码器核对（约束 C3）

构建后实测接线检查（原始证据见 `unit-test/attempts/0002/dual_path_check.log.txt`）：

```python
import simplejson, simplejson.encoder, simplejson.scanner
from simplejson._speedups import make_encoder, make_scanner
assert simplejson.encoder.c_make_encoder is make_encoder   # True
assert simplejson.scanner.c_make_scanner is make_scanner   # True
```

`encoder.py` 中仍保留 `if c_make_encoder is not None: _iterencode = c_make_encoder(...)`，C 编码器未被禁用；`use_decimal` 默认 `True`、`allow_nan` 默认 `False` 未变。测试中的 `_toggle_speedups(False)` 仅用于一致性验证并在 finally 中恢复，未构成生产代码回退（约束 C3）。

## 构建产物核对（约束 C5）

`build/` 目录与 `simplejson/_speedups.cpython-311-x86_64-linux-gnu.so` 均被 `.gitignore` 忽略：`git check-ignore build simplejson/_speedups.cpython-311-x86_64-linux-gnu.so` 返回 0，二者未出现在 `git status --porcelain` 中，未提交。

## 测试覆盖核对

`simplejson/tests/test_decimal.py` 新增用例覆盖：

| 策略 | 用例 | 值位置 | 键位置 | 嵌套结构 |
| --- | --- | --- | --- | --- |
| `allow_nan=True` | `test_decimal_nan_allow` / `test_decimal_nan_key` / `test_decimal_nan_nested` | NaN/sNaN/Infinity/-Infinity → `NaN`/`NaN`/`Infinity`/`-Infinity` | NaN/Infinity/-Infinity | 多级 list/dict |
| `ignore_nan=True` | `test_decimal_nan_ignore` / `test_decimal_nan_key` / `test_decimal_nan_nested` | → `null` | → `"null"` | 多级 list/dict |
| `allow_nan=False`（含默认） | `test_decimal_nan_deny` / `test_decimal_nan_key` / `test_decimal_nan_nested` | → `ValueError` | → `ValueError` | → `ValueError` |
| 有限精度（R1） | `test_decimal_precision` / `test_decimal_trailing_zero` | `str(d)` 不变（'1.0'/'10.00'/'0.000'/'1.2300'/'1E+2'） | 值/键/嵌套 | — |
| float 无漂移（R5） | `test_float_no_drift` | repr 不变 + 非有限 allow_nan/ignore_nan | 值/键/嵌套 | — |

`_assert_both_encoders` 辅助方法在单次 `unittest discover` 下通过 `_toggle_speedups(False)` 显式覆盖 C 与纯 Python 两条编码路径（finally 恢复），满足「两条编码器路径」验证要求。

## 实现正确性分析

### 纯 Python 后端（encoder.py）

- 新增 `decimalstr`，语义与既有 `floatstr` 对齐：`is_nan` → `NaN`（`sNaN` 归一为 `NaN`），`is_infinite` → 按符号 `Infinity`/`-Infinity`，否则 `str(o)` 保留精度；随后按 `ignore_nan`/`allow_nan` 输出 `null` 或抛 `ValueError`。
- 4 处 Decimal 分支（list 值、dict 键、dict 值、顶层）统一改走 `_decimalstr`；`_make_iterencode` 新增 `_decimalstr` 形参，唯一调用点（`encoder.py:407`）按序传入 `floatstr, decimalstr`，无其他调用方受影响。

### C 后端（_speedups.c）

- 新增 `encoder_encode_decimal`：`is_finite` 为真 → `PyObject_Str(obj)` 保留精度；否则复用 `allow_or_ignore_nan` 与 `state->JSON_NaN/Infinity/NegInfinity`，`is_nan` 归一 `sNaN`→`NaN`，`is_signed` 区分 `-Infinity`。
- 键分支 `encoder_stringify_key` 与值分支 `encoder_listencode_obj` 均已接入；键 token 经 `encoder_encode_string` 加引号，与纯 Python 后端键行为一致。

### 双后端一致性（R3）

实测 `_toggle_speedups(False)` 后 C 路径与纯 Python 路径对有限 Decimal（精度/尾零）、非有限 Decimal（三种策略）、键位置、嵌套结构与普通 float 的输出完全一致（`DUAL-PATH CONSISTENT`，原始证据见 `unit-test/attempts/0002/dual_path_check.log.txt`）。

## 基线对照

- baseline_snapshot：`4d32cb193eb1f443bbaf090348206f8c1de54f0d04489d99e35f08c403ef069b`
- review_snapshot：`3d3f2aeeacc5f22b87a0b47582f8a9a1b959f4cc51d2a1c86e46a939cf66a80e`
- source_snapshot：`519f124f23121753e37d4e53f3ab2da9ab9bbf9442cdbc17002ea5424adc1d34`
- test_snapshot：`bd72cd2ded381c924f082c35290552c8e6017a05c82d58b7e07f6cae1672fe00`

以上 ID 与 implement 阶段 `implementations/source.json` 完全一致（构建产物 `.so` 与 `build/` 已排除），证明本轮 review 对应实现最终快照。
