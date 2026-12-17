本轮完成。仅更新用户可见说明，未新增功能。

## 变更内容

**`CHANGES.txt`**
- 顶部新增 `Version 4.1.2 (unreleased)` 条目，说明 `dump`／`dumps`／`JSONEncoder` 现在对非有限 `decimal.Decimal` 应用 `allow_nan`／`ignore_nan` 策略（纯 Python 与 C 加速编码器均生效），并明确：
  - 有限 Decimal 精度无变化（仍走 `str()`，尾零保留，如 `Decimal('10.00')` → `10.00`，不是 `10` 或 `10.0`）。
  - `allow_nan=True` → 规范 token `NaN`/`Infinity`/`-Infinity`，`sNaN` 归一为 `NaN`；并给 `dumps(Decimal('sNaN'), allow_nan=True)` → `'NaN'`、`dumps(Decimal('-Infinity'), allow_nan=True)` → `'-Infinity'` 例子。
  - `ignore_nan=True` → `null`，且覆盖 `allow_nan`；给 `dumps(Decimal('NaN'), ignore_nan=True)` → `'null'` 例子。
  - 默认 `allow_nan=False` → 抛 `ValueError`。

**`simplejson/encoder.py`**
- 扩展 `JSONEncoder.__init__` 的 `use_decimal` 参数说明：明确有限 Decimal 经 `str()` 保留全精度与尾零；非有限值（NaN、sNaN、Infinity、-Infinity）与 float 同策略，含 `sNaN`→`NaN` 归一、`ignore_nan`→`null`、默认拒绝的具体边界。（`allow_nan`／`ignore_nan` 参数说明在之前已补充对 Decimal 的引用，本轮保持。）

## 本地验证

编译（按要求）：
```
python3 setup.py build_ext --inplace   # 成功
```

指定 UT 命令：
```
python3 -m unittest discover -s simplejson/tests
```
- 退出码：`0`
- 结果：`Ran 227 tests in 0.526s` — `OK (skipped=30)`

额外双后端 + doctest 确认（`_cibw_runner`，含 `simplejson.encoder` docstring 的 doctest）：
```
python3 -m simplejson.tests._cibw_runner .
```
- 退出码：`0`
- 结果：`Ran 460 tests in 1.153s` — `OK (skipped=71)`

`git status` 显示 `CHANGES.txt`、`_speedups.c`、`encoder.py`、`test_decimal.py` 四个改动（另有既存的 `.trae/`）；构建产物仍被 `.gitignore` 覆盖，未提交。本轮只做 review 和 UT，未执行模拟编译、部署、功能测试、AB 或 CD。