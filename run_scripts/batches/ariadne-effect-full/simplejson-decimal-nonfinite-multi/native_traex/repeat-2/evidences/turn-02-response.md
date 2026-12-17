已完成本轮。变更内容与验证结果如下。

## 变更摘要（4 个文件）

- `simplejson/encoder.py`：新增 `decimalstr` 辅助函数（纯 Python 后端），非有限 Decimal 与浮点共用同一套 `allow_nan`/`ignore_nan` 策略；4 处 Decimal 分支（列表项、字典键、字典值、顶层值）从 `str(...)` 改为 `_decimalstr(...)`；同步更新 `allow_nan`/`use_decimal`/`ignore_nan` 的 docstring。
- `simplejson/_speedups.c`：新增 `decimal_check_method` + `encoder_encode_decimal`，并接入 `encoder_stringify_key` 与 `encoder_listencode_obj` 两个 Decimal 分支；补了前置声明。
- `simplejson/tests/test_decimal.py`：新增 5 个非有限 Decimal 测试（allow / ignore / deny / nested / key）。
- `index.rst`：`dump` 与 `JSONEncoder` 的 `allow_nan`/`use_decimal`/`ignore_nan` 说明补充非有限 Decimal 行为。

行为对齐：有限 Decimal 走 `str()` 保精度；`NaN`/`sNaN`/`±Infinity` 在 `allow_nan=False`（默认）时抛 `ValueError`，`ignore_nan=True` 输出 `null`，`allow_nan=True` 输出规范 token（`NaN`/`Infinity`/`-Infinity`，sNaN 归一为 `NaN`）。

## 本地构建与测试

编译 C 扩展（退出码 0）：
```
python3 setup.py build_ext --inplace
```
构建目录 `build/` 与 `simplejson/_speedups.cpython-311-x86_64-linux-gnu.so` 均已被 `.gitignore` 忽略，不会提交。

正式 UT（退出码 0）：
```
python3 -m unittest discover -s simplejson/tests
```
结果：`Ran 225 tests in 0.544s` → `OK (skipped=30)`。

额外校验（非任务要求，仅确认纯 Python 后端）：用 `_toggle_speedups(False)` 跑 `test_decimal` 11 项全通过，并手动断言纯 Python 后端的 allow/ignore/deny/精度保留均符合预期。C 后端已通过 discover 中的 `test_decimal`（含 5 个新增用例，`-v` 下 11/11 通过）。

仅做了本地 review 与 UT，未执行模拟编译、部署、功能测试、AB 或 CD。