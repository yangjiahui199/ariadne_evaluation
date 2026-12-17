本轮已完成用户可见说明的补充，仅更新文档、无功能改动。

## 本轮实际变更

仅文档：
- `CHANGES.txt`：顶部新增 `Version 4.1.2 (unreleased)` 条目，写清：
  - 有限 `decimal.Decimal` 精度无变化（仍全精度、保留尾零，如 `Decimal('10.00')` → `'10.00'`、`Decimal('0.00')` → `'0.00'`）；
  - 非有限（`NaN`/`sNaN`/`Infinity`/`-Infinity`）在 `allow_nan=True` 时输出 `NaN`/`Infinity`/`-Infinity`（`sNaN` 归一为 `NaN`），`ignore_nan=True` 时输出 `null`，默认 `allow_nan=False` 抛 `ValueError`；两种后端（纯 Python 与 C）一致。
- `index.rst`：扩展「Using Decimal instead of float」小节，新增可执行的 doctest 兼容例子（有限精度 `10.00`/`0.00`，非有限三种策略各一例），并以散文说明 `allow_nan=False`（默认）抛 `ValueError`。此前的 `dump()`/`JSONEncoder` 参数说明（`allow_nan`/`use_decimal`/`ignore_nan` 补充非有限 Decimal）保持有效。

## 构建与验证

编译（退出码 0，无 C 变更、产物已最新）：
```
python3 setup.py build_ext --inplace
```

文档 doctest 校验（退出码 0）：
```
python3 -m doctest index.rst
```
确认新增例子输出与实际实现一致，且未破坏既有 doctest。

正式 UT（退出码 0）：
```
python3 -m unittest discover -s simplejson/tests
```
结果：`Ran 228 tests in 0.524s` → `OK (skipped=30)`。

仅做了本地 review 与 UT，未执行模拟编译、部署、功能测试、AB 或 CD。构建目录 `build/` 与 `.so` 仍被 `.gitignore` 忽略，不会提交。