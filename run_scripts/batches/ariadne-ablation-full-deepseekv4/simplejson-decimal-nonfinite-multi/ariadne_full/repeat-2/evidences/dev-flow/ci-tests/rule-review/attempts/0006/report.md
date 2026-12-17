# rule_review — 累计交付一致性复核（review-only）

结论：**一致，无真实缺陷**。本轮未做任何修复或新功能/改动。

## (1) 改动范围边界

| 文件 | 是否在允许范围 | 说明 |
| --- | --- | --- |
| CHANGES.txt | 是 | 新增 Version 4.1.2 说明条目 |
| simplejson/__init__.py | 是 | 仅 dump/dumps docstring 文本 |
| simplejson/encoder.py | 是 | Decimal 分支 + JSONEncoder docstring 文本 |
| simplejson/_speedups.c | 是 | 仅 Decimal 相关分支（encoder_encode_decimal + 值/键分支调用点） |
| simplejson/tests/test_decimal.py | 是 | 回归测试 |

- 未改依赖：`setup.py`、`pyproject.toml` 无 `install_requires`/`dependencies` 变更。
- 未禁用 C 编码器：`c_make_encoder`/`c_make_scanner` 接线有效（is 断言成立且非 None）。
- 无强制回退纯 Python：`_make_iterencode` 仅在 `c_make_encoder is None` 时使用；测试用例内 `_toggle_speedups(False)` 均在 `finally` 中恢复 `True`。

## (2) 实现与测试一致性

- 纯 Python `decimalstr`：`is_nan()`→`NaN`（覆盖 sNaN）、`is_infinite()+is_signed()`→`-Infinity`/`Infinity`、有限→`str(o)`；策略 `ignore_nan`→`null` > `not allow_nan`→`ValueError` > `allow_nan`→规范 token。与 `floatstr` 一致。
- C `encoder_encode_decimal`：复用 `allow_or_ignore_nan`（JSON_IGNORE_NAN/JSON_ALLOW_NAN），非有限→null/规范 token/ValueError，有限→`PyObject_Str`。值分支（`encoder_listencode_obj`）与键分支（`encoder_stringify_key`）均已接入。
- 有限精度：两后端均走 `str()`/`PyObject_Str`，不先转 `float()`，尾零保留（`0.00`→`0.00`、`1.50`→`1.50`、`1234567890.1234567890` 无损）。
- 测试覆盖两种后端（`test_python_and_c_backends` 内切换）、三种非有限策略、sNaN 与嵌套值、字典键、有限精度样例；未跳过旧用例、未放松断言、无外部服务。

## (3) 用户可见说明一致性

CHANGES.txt、`JSONEncoder.__init__` docstring、`__init__.py` 的 `dump`/`dumps` docstring 描述的有限精度/尾零、非有限三策略（sNaN→NaN）、两后端一致，均与实际行为一致（已逐例实测验证）。

## 未发现缺陷

唯一可注意点（非缺陷）：纯 Python 拒绝时的 ValueError 消息附带 `repr(o)`（`...: Decimal('NaN')`），C 路径不带（`Out of range decimal values are not JSON compliant`）——与既有浮点路径（`floatstr` 带 repr、`encoder_encode_float` 不带）完全同构，属等价文案，符合 AC-8，不影响任何断言。
