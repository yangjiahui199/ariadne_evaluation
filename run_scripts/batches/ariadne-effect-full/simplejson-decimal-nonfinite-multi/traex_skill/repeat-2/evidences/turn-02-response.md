本轮完成。变更如下：

## 变更内容

**`simplejson/encoder.py`**（纯 Python 编码器）
- 新增 `decimalstr` 闭包：有限 Decimal 走 `str(o)` 保留精度；非有限 Decimal（NaN、sNaN、±Infinity）映射为规范 token（`sNaN` → `NaN`），并应用与浮点一致的策略：`ignore_nan=True` → `null`，否则 `allow_nan=False` → `ValueError`，否则输出 token。
- `_make_iterencode` 增加 `_decimalstr` 参数，将四个 Decimal 编码点（顶层值、列表项、字典值、字典键）从 `str(...)` 改为 `_decimalstr(...)`。
- 更新 `allow_nan`／`ignore_nan`／`use_decimal` 文档说明。

**`simplejson/tests/test_decimal.py`**
- 新增 `TestDecimalNonFinite`：显式 `_toggle_speedups(False)` 覆盖纯 Python 路径（并在 tearDown 恢复原 speedups 状态，避免干扰 `NoExtensionTestSuite`），覆盖拒绝、规范 token、null 覆盖、嵌套容器、Decimal 键、有限精度保留。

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
- 结果：`Ran 226 tests in 0.529s` — `OK (skipped=30)`

额外确认双后端路径（`_cibw_runner`，C + 纯 Python 两遍）：
```
python3 -m simplejson.tests._cibw_runner .
```
- 退出码：`0`
- 结果：`Ran 458 tests in 1.128s` — `OK (skipped=71)`

构建产物（`simplejson/_speedups.cpython-311-*.so`、`build/`）已被 `.gitignore` 覆盖，`git status` 仅显示 `encoder.py`、`test_decimal.py` 两个改动（另有既存的 `.trae/`）。

## 说明

本轮按标题只改纯 Python 编码器，未触碰 `_speedups.c` 的 Decimal 分支；C 编码器当前对非有限 Decimal 仍是 `str(o)` 直出，尚未对齐，留待后续轮次。未执行模拟编译、部署、功能测试、AB 或 CD。