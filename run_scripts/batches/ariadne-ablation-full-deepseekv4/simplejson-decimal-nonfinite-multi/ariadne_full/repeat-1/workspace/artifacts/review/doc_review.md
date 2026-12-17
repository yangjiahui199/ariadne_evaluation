# 用户可见说明文档变更 — 本地 Review

范围：`CHANGES.txt`、`index.rst`、`simplejson/__init__.py`、`simplejson/encoder.py`
中关于 `Decimal` 序列化的说明文字。本次仅核对说明是否如实覆盖代码行为，不改动代码。

## 1. 核对口径

说明文字须如实覆盖两点：

1. **有限 Decimal 精度无变化**：`Decimal('0.00')` → `'0.00'`、`Decimal('1.10')` →
   `'1.10'`，不先转 `float`、保留有效数字与已有尾零。
2. **NaN/sNaN/Infinity 三态行为**：`allow_nan=False` 拒绝并抛 `ValueError`、
   `ignore_nan=True` 输出 `null`、`allow_nan=True` 输出规范 token
   `NaN`/`Infinity`/`-Infinity` 且 `sNaN` 映射为 `NaN`。

代码侧事实（供对照，非本次改动对象）：

- 纯 Python：`simplejson/encoder.py` 的 `decimalstr()`（有限直接 `str(o)`；
  非有限 `is_nan()`→`NaN`、`is_signed()`→`-Infinity`、否则 `Infinity`，随后套用
  `ignore_nan`/`allow_nan` 三态）。
- C：`simplejson/_speedups.c` 的 `encoder_encode_decimal()`（有限 `PyObject_Str`；
  非有限 `is_nan`→`JSON_NaN`、`is_signed`→`JSON_NegInfinity`、否则 `JSON_Infinity`，
  拒绝/null/token 与 Python 一致），键值分支 `encoder_stringify_key`（行 1066）与
  值分支 `encoder_listencode_obj`（行 3158）均已接入。
- 普通 `float` 分支（`floatstr`/`encoder_encode_float`）未改动。

## 2. 逐文件核对

| 文件/位置 | 结论 |
|---|---|
| `CHANGES.txt` Unreleased（行 1–16） | ✅ 覆盖有限精度无变化（保留精度与尾零、不先转 float，含 `0.00`/`1.10` 例子）与三态行为（默认 `allow_nan=False` 抛 `ValueError`、`ignore_nan=True` 输出 `null`、`allow_nan=True` 输出 `NaN`/`Infinity`/`-Infinity` 且 `sNaN`→`NaN`）；并声明两种编码器、顶层/嵌套/键均生效，普通 `float` 不受影响。均与代码一致。 |
| `index.rst` `dumps` 的 `use_decimal`（行 268–279） | ✅ 有限值保留有效数字与尾零、不先转 float（`0.00`→`0.00`、`1.10`→`1.10`）；非有限三态与 `sNaN`→`NaN`，两种编码器、顶层/嵌套/键均覆盖。`0.00` 写为不带引号的 JSON 数字 token，正确。 |
| `simplejson/__init__.py` `dump` docstring（行 195–207） | ✅ 与 index.rst 一致，措辞略简（`raise ValueError` 未用 RST 角色，`null`/token 描述一致）。 |
| `simplejson/__init__.py` `dumps` docstring（行 334–346） | ✅ 与 `dump` 一致，完整覆盖两个验收点。 |
| `simplejson/encoder.py` `JSONEncoder` `use_decimal`（行 209–219） | ✅ 有限精度与尾零（`0.00`→`'0.00'`、`1.10`→`'1.10'`）、不先转 float；非有限三态 + `sNaN`→`NaN`，含嵌套/键覆盖与普通 float 不受影响。 |

## 3. 发现与备注

- 无实质不符：四处说明均如实反映代码行为，且 `unittest` 回归（`test_decimal.py`）
  的断言与说明文字一致（三态 + 有限尾零 + float 无漂移 + 两种编码器）。
- 次要措辞观察（不需修改）：`sNaN` 在 Python 中 `hash(Decimal('sNaN'))` 会抛
  `TypeError`，因此无法作为 dict 键出现；文档中“used as dict keys”对 `sNaN`
  不适用，但该短语修饰的是“非有限值整体”（`NaN`/`Infinity`/`-Infinity` 确实可作
  键），语义无误导，`test_decimal_nonfinite_key` 的注释亦已说明此点。
- 结论：**说明文字如实覆盖，无需修改**。
