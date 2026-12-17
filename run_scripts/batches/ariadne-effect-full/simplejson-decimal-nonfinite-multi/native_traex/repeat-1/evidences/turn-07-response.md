本轮完成。仅更新用户可见说明，未新增功能。

## 实际变更

**`CHANGES.txt`**
- 顶部新增 `Version 4.1.2 (unreleased)` 条目，说明 `simplejson.dumps`/`dump` 在 `use_decimal=True`（默认）下对非有限 `Decimal`（`NaN`/`sNaN`/`Infinity`/`-Infinity`）套用既有 `allow_nan`/`ignore_nan` 策略，两个后端一致；并明确三种策略结果与「有限 `Decimal` 精度不变、保留尾零」的兼容性例子（`Decimal('10.00')` → `'10.00'`）。

**`index.rst`**
- `use_decimal` 编码参数说明：写清有限值按 `str(value)` 序列化保留尾零；非有限值遵循 `allow_nan`/`ignore_nan`（allow → 规范 token，`sNaN` 归并为 `NaN`；ignore → `null`；默认 → `ValueError`）。
- “Using Decimal instead of float” 示例补充可执行 doctest 例子（`10.00`、`NaN`、`sNaN`、`Infinity` 的 allow/ignore 输出）。

**`simplejson/__init__.py`**
- `dump` 与 `dumps` 的 `use_decimal` 参数文档同步补齐上述行为与兼容例子。

（`simplejson/encoder.py` 的 `JSONEncoder.__init__` 说明已在前面轮次更新，本轮未再改动。）

## 本地 review 结论
- 三处说明措辞一致：有限精度无变化、非有限值三策略、`sNaN`→`NaN`、兼容例子（尾零 `10.00`）。
- 仅文档/说明改动，无功能变更，未改依赖、未禁用 C 编码器。
- 新增的 `index.rst` doctest 例子已显式运行通过（`Doctest: index.rst ... ok`），且在 C 与纯 Python 两种后端下输出一致。
- 构建产物仍被 `.gitignore` 忽略，不提交。

## UT 结果

编译：
```
python3 setup.py build_ext --inplace   # 已是最新；_speedups.so 仍存在
```

主命令：
```
python3 -m unittest discover -s simplejson/tests
```
结果：
```
Ran 225 tests in 0.517s
OK (skipped=30)
退出码: 0
```

补充验证（C + 纯 Python 双后端 + doctest，`_cibw_runner`）：
```
Ran 456 tests in 1.145s
OK (skipped=71)
退出码: 0
```

未执行模拟编译、部署、功能测试、AB 或 CD。