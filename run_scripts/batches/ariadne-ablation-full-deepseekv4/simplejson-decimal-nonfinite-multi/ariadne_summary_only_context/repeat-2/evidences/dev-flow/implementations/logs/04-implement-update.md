# implement — 仅文档变更轮（第 4 轮，docs-only）

## 结论

succeeded — 四项实现门禁（todos_implemented / diff_valid / scope_valid / snapshot_recorded）全部 passed，状态为 `implemented, awaiting ci_test`。

## 本轮范围

按最新有效需求计划（plan-simplejson-decimal-nonfinite，仅文档变更），本轮只修改说明文档，不新增功能、不改任何运行时代码实现或测试逻辑：

- `CHANGES.txt` Unreleased 段
- `simplejson/encoder.py` 的 `JSONEncoder.__init__` docstring（allow_nan / use_decimal / ignore_nan 三段）
- `simplejson/__init__.py` 的 `dumps()` / `dump()` docstring（各 allow_nan / use_decimal / ignore_nan 三段）
- `index.rst` 的 dumps / JSONEncoder 参数段与 Infinite and NaN Number Values 示例

## 文档变更内容

1. 有限 Decimal 无变化（R1）：多处明确写出有限 Decimal 输出等于 `str(value)`、保留完整精度与既有尾零格式（`Decimal('10.00')`→`'10.00'`、`Decimal('1E+2')`→`'1E+2'`）、不转 `float`。
2. 非有限三策略（R2）：写出 `NaN`/`sNaN`/`Infinity`/`-Infinity` 在 `use_decimal=True` 下遵循与 float 相同的策略——`allow_nan=True` → `NaN`/`NaN`(sNaN 归一)/`Infinity`/`-Infinity`；`ignore_nan=True` → `null`；默认 `allow_nan=False` → `ValueError`；并说明对象键与嵌套结构与顶层一致。
3. 双后端一致（R3）：CHANGES.txt 与 index.rst 均写明纯 Python 与 C 编码后端行为一致。
4. 旧接口与默认值不变（R4）：保留 `use_decimal=True`、`allow_nan=False`、`ignore_nan=False` 默认值与签名，明确 allow_nan 默认 False。
5. float 无漂移（R5）：明确普通 float 编码不变。
6. 兼容性示例（R6）：CHANGES.txt 与 index.rst 给出 `json.dumps(Decimal('10.00'))`、`json.dumps(Decimal('NaN'), allow_nan=True)`、`json.dumps(Decimal('sNaN'), allow_nan=True)`、`json.dumps(Decimal('Infinity'), ignore_nan=True)` 等示例。

## 与实现一致性核对（本地 review）

- 三策略与 `simplejson/encoder.py` 的 `decimalstr`（`is_nan`→`'NaN'`、`is_infinite`→`'Infinity'/'−Infinity'`、有限→`str(o)`、`ignore_nan`→`'null'`、`not allow_nan`→`ValueError`）一致。
- C 端 `simplejson/_speedups.c` 的 `encoder_encode_decimal`（`is_finite` 有限走 `PyObject_Str`、非有限按 `allow_or_ignore_nan` 分支、`JSON_IGNORE_NAN`→None、`is_nan`→JSON_NaN、`is_signed` 选 Infinity 符号）一致；sNaN 经 `is_nan` 归一为 NaN。
- 实测：C 后端与 `_toggle_speedups(False)` 纯 Python 后端对 NaN/sNaN/Infinity/-Infinity 的 allow_nan/ignore_nan/默认拒绝三种策略输出一致；有限 `1.0/10.00/0.000/1E+2/1234567890.1234567890` 输出等于 `str(d)`。

## 验证

- `python3 -m unittest discover -s simplejson/tests` 退出码 0，`Ran 228 tests ... OK (skipped=30)`；命令文本、退出码、完整输出保存于 `artifacts/dev-flow/ci-tests/unit-test/attempts/0004/`。
- `python3 -m py_compile simplejson/encoder.py simplejson/__init__.py` 通过。
- git diff 核对：本轮新增 `index.rst` 与 `simplejson/__init__.py` 仅文档/docstring；`simplejson/encoder.py` 本轮仅改 docstring；`simplejson/_speedups.c` 与 `simplejson/tests/*` 本轮未改动（其相对 HEAD 的未提交差异为先前实现轮次既有内容）。

## 快照

- source_snapshot `34d314b5…`（13 项）
- test_snapshot `7430fc98…`（35 项，与上一轮一致，证明无测试改动）
- review_snapshot `ca66b966…`（61 项）
- 生成时间 `2026-12-06T17:18:30Z`
