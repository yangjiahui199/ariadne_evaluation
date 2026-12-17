# rule_review — 本地 review 报告（attempt 0003）

- baseline（HEAD）: `846618cadca93299e92f67492590a20f0a06790a`
- reviewed_at: 2026-12-06T16:55:21Z（本地 2026-12-07 00:55:21 +0800）
- scope: 仅本地静态 review + 文档示例核验；未执行编译/部署/功能测试/AB/CD。

## 0. 任务目标

核验已落地的 `simplejson.dumps` Decimal 序列化说明：CHANGES.txt 新增的 4.1.2
发布说明，以及 `simplejson/encoder.py` 中 `JSONEncoder.__init__` 的
`allow_nan` / `use_decimal` / `ignore_nan` 三个参数 docstring 的补充说明。

## 1. diff 是否为“docs-only”

**结论：整体工作区 diff 并非纯 docs-only。** `git diff --stat` 显示 4 个
tracked 文件变化：

```
CHANGES.txt                      | 45 +++++++++
simplejson/_speedups.c           | 64 +++++++++++++
simplejson/encoder.py            | 50 +++++++++----
simplejson/tests/test_decimal.py | 97 ++++++++++++++++++++++++
```

逐文件判定：

- `CHANGES.txt`：**纯文档**，仅新增 4.1.2 发布说明与示例，无代码。
- `simplejson/encoder.py`：**文档 + 功能代码**。docstring 三处（`allow_nan`、
  `use_decimal`、`ignore_nan`）为说明文档；但同文件还新增了 `decimalstr`
  闭包，并把 4 处 `str(value)/str(key)/str(o)` 的 Decimal 序列化调用点改为
  `_decimalstr(...)`，`_make_iterencode` 签名新增 `_decimalstr` 参数。
- `simplejson/_speedups.c`：**功能代码**。新增 `encoder_encode_decimal`，并接线
  值路径（`encoder_listencode_obj`）与键路径（`encoder_stringify_key`）。
- `simplejson/tests/test_decimal.py`：**测试**。新增 7 个用例 + `_both_encoders`
  辅助方法（使 `unittest discover` 覆盖 C 与纯 Python 两条编码路径）。

因此：**“diff 为 docs-only（仅说明文档，无功能代码变更）”这一表述不成立**，
除非把范围严格限定在 CHANGES.txt 这一个文件上。本次变更是一组“文档 + 实现 +
测试”的完整特性变更，文档准确描述了新实现的 non-finite Decimal 行为。

## 2. 有限 Decimal 精度无变化 —— 成立

- 纯 Python 路径：`decimalstr` 对 `o.is_finite()` 为真时直接 `return _str(o)`，
  与原 `str(value)` 行为一致；有限值不经过 `float`。
- C 路径：`encoder_encode_decimal` 对 `is_finite` 为真时直接
  `return PyObject_Str(obj)`，与原 `PyObject_Str` 行为一致。
- 结论：有限 Decimal 的精度与尾零序列化行为未改变，仍等价于 `str()`。
  核验（见 `doc_examples.log`）：`Decimal('1.2300') -> '1.2300'`、
  `Decimal('0.00') -> '0.00'`。

## 3. NaN/sNaN/Infinity 行为说明准确 —— 成立

默认值经 `encoder.py` 确认：`use_decimal=True`、`allow_nan=False`、
`ignore_nan=False`。三种策略两端（C / 纯 Python）一致：

- `allow_nan=False`（默认）→ 抛 `ValueError`。
- `allow_nan=True` → `NaN`/`Infinity`/`-Infinity`，其中 `sNaN` 归一化为 `NaN`
  （两端都先走 `is_nan()`，避免 `sNaN` 符号比较触发 `InvalidOperation`）。
- `ignore_nan=True` → 输出 `null`，且覆盖 `allow_nan=True`。

C 路径 `_speedups.c` 使用 `s->allow_or_ignore_nan` 位域，先判
`JSON_IGNORE_NAN` 再判 allow/deny，与文档描述的优先级一致。

## 4. CHANGES.txt 兼容示例准确 —— 成立

对 CHANGES.txt 中全部 9 个示例逐条以实际运行核验（默认 C 编码器；另以
`_toggle_speedups(False)` 复核纯 Python 编码器），输出见 `doc_examples.log`，
全部与文档一致：

- 有限：`1.2300`、`0.00` 保留尾零。
- 默认 deny：`Decimal('Infinity')` → `ValueError`。
- allow：`NaN`→`'NaN'`、`sNaN`→`'NaN'`、`Infinity`→`'Infinity'`、
  `-Infinity`→`'-Infinity'`。
- ignore：`NaN`→`'null'`；allow+ignore：`Infinity`→`'null'`。

## 5. 一处已核实的轻微措辞差异（非新问题，不影响结论）

`ValueError` 消息在 C 与纯 Python 路径措辞不同：

- C 路径（默认，含既有 float 分支 `_speedups.c:2798` 与新增 Decimal 分支
  `_speedups.c:2860`）：`Out of range float values are not JSON compliant`。
- 纯 Python 路径（既有 `floatstr` `encoder.py:375` 与新增 `decimalstr`
  `encoder.py:399`）：`Out of range float values are not JSON compliant: <repr>`。

CHANGES.txt 示例展示的消息与默认 C 路径完全一致；该 C/Python 消息后缀差异是
既有 float 行为的一贯模式，非本次新增不一致。文档无需修改。

## 结论

- 说明文档（CHANGES.txt 与 encoder.py 三处 docstring）**准确**：有限 Decimal
  精度/尾零无变化、non-finite 在 `allow_nan`/`ignore_nan` 下的行为及优先级
  描述正确、兼容示例逐条可复现。
- 但整体 diff **不是** docs-only：`_speedups.c`、`encoder.py`、`test_decimal.py`
  包含功能代码与测试，正是这些实现赋予了文档所述行为。
- rule_review: passed（本地 review 范围；未执行编译/部署/功能测试/AB/CD）。
