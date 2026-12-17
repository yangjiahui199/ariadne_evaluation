# rule_review — 当前候选变更本地 review

## 结论

**passed** — 变更全部落在需求计划允许范围内，未修改依赖，未禁用 C 编码器，测试覆盖三种非有限值策略（allow_nan=False / ignore_nan=True / allow_nan=True）。

## 变更范围核对（约束 C1）

`git diff --name-only` 实际改动仅 4 个文件，全部在需求计划 `约束 C1` 允许范围内：

| 文件 | 允许？ | 说明 |
| --- | --- | --- |
| `simplejson/encoder.py` | 是 | 仅 Decimal 相关分支（4 处值/键分支 + `decimalstr` + `_make_iterencode` 形参） |
| `simplejson/_speedups.c` | 是 | 仅 Decimal 相关分支（值分支 `encoder_listencode_obj`、键分支 `encoder_stringify_key` + `encoder_encode_decimal` + 前向声明） |
| `simplejson/tests/test_decimal.py` | 是 | 新增非有限 Decimal 测试 |
| `CHANGES.txt` | 是 | Unreleased 段说明 |

未触及任何允许范围之外的文件。

## 依赖核对（约束 C2）

`setup.py`、`pyproject.toml` 均存在且**未出现在 diff 中**。未修改任何依赖配置。

## C 编码器核对（约束 C3）

构建后实测接线检查：

```python
import simplejson, simplejson.encoder, simplejson.scanner
from simplejson._speedups import make_encoder, make_scanner
assert simplejson.encoder.c_make_encoder is make_encoder   # True
assert simplejson.scanner.c_make_scanner is make_scanner   # True
```

`encoder.py` 中仍保留 `if c_make_encoder is not None: _iterencode = c_make_encoder(...)`，C 编码器未被禁用。

## 测试覆盖核对（三种非有限值行为）

`simplejson/tests/test_decimal.py` 新增用例覆盖：

| 策略 | 用例 | 值位置 | 键位置 |
| --- | --- | --- | --- |
| `allow_nan=True` | `test_decimal_nan_allow` / `test_decimal_nan_key` | NaN/sNaN/Infinity/-Infinity → `NaN`/`NaN`/`Infinity`/`-Infinity` | NaN/Infinity/-Infinity |
| `ignore_nan=True` | `test_decimal_nan_ignore` / `test_decimal_nan_key` | → `null` | → `"null"` |
| `allow_nan=False`（含默认） | `test_decimal_nan_deny` / `test_decimal_nan_key` | → `ValueError` | → `ValueError` |
| 有限精度（R1） | `test_decimal_precision` | `str(d)` 不变 | — |

## 实现正确性分析

### 纯 Python 后端（encoder.py）

- 新增 `decimalstr`，语义与既有 `floatstr` 对齐：`is_nan` → `NaN`（`sNaN` 归一为 `NaN`），`is_infinite` → 按符号 `Infinity`/`-Infinity`，否则 `str(o)` 保留精度；随后按 `ignore_nan`/`allow_nan` 输出 `null` 或抛 `ValueError`。
- 4 处 Decimal 分支（list 值 L563、dict 键 L623、dict 值 L695、顶层 L771）统一改走 `_decimalstr`。

### C 后端（_speedups.c）

- 新增 `encoder_encode_decimal`：`is_finite` 为真 → `PyObject_Str(obj)` 保留精度；否则复用 `allow_or_ignore_nan` 与 `state->JSON_NaN/Infinity/NegInfinity`，`is_nan` 归一 `sNaN`→`NaN`，`is_signed` 区分 `-Infinity`。
- 键分支（L1067）与值分支（L3154）均已接入；`encoder_stringify_key` 返回的 token 经 `encoder_encode_string` 加引号，与纯 Python 后端键行为一致。

### 双后端一致性（R3）

除 `unittest discover`（C 路径）外，另以 `simplejson._toggle_speedups(False)` 实测纯 Python 路径，三种策略在值/键位置输出完全一致（含有限 Decimal 精度不变）。

## 本次 review 中发现并修复的测试缺陷

初跑 `test_decimal_nan_key` 失败：该用例将 `Decimal('sNaN')` 用作 dict 键，但 Python 中信令 NaN **不可哈希**（`hash(Decimal('sNaN'))` → `TypeError: Cannot hash a signaling NaN value`），导致 `{d: 1}` 构造即抛错。sNaN 作为 dict 键在 Python 中不可能出现。

修复：从键位置用例中移除 `sNaN`（值位置的 sNaN→NaN 归一仍由 `test_decimal_nan_allow/ignore/deny` 完整覆盖），并在测试中加注释说明原因。此改动仅限 `simplejson/tests/test_decimal.py`（允许范围），不降低有效断言（sNaN 键路径本就不可达）。

## 基线对照

- baseline_snapshot：`4d32cb193eb1f443bbaf090348206f8c1de54f0d04489d99e35f08c403ef069b`
- review_snapshot：`25f97313c7d12cebad0cb0a63319bf0b7745515b7b615687bbc2ecbb90051b1b`
- source_snapshot：`519f124f23121753e37d4e53f3ab2da9ab9bbf9442cdbc17002ea5424adc1d34`（与 implement 阶段一致，业务源码未再变动；构建产物 `.so` 已按 `dev_sim snapshot --exclude` 排除，见 meta）
