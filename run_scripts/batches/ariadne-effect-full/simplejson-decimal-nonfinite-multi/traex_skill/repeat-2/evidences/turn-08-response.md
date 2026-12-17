本轮为复核，未做任何改动。逐项核对结论如下：

## 复核结论：无缺陷，无需改动

**1. 实现一致性（`encoder.py` vs `_speedups.c`）**
- 有限 Decimal：纯 Python `decimalstr` 走 `str(o)`，C `encoder_encode_decimal` 走 `PyObject_Str(obj)` —— 均保留全精度与尾零（`Decimal('10.00')` → `10.00`）。
- 非有限判定顺序两后端一致：`is_finite` →（非有限时）`is_nan` →（否则）`is_signed`。
- `sNaN`/`NaN` → `NaN`，`Infinity` → `Infinity`，`-Infinity` → `-Infinity`，两端一致。
- 策略优先级一致：`ignore_nan` 先于 `allow_nan` 生效（`null` 覆盖 token）；`allow_nan=False`（默认）→ `ValueError`。
- 覆盖范围一致：顶层值、列表项、字典值、字典键，两端均已接入（纯 Python 4 处、C 2 处）。

**2. 边界核对**
- 有限 Decimal 精度与尾零无变化 ✅
- 普通 float 行为无漂移（float 分支未改动，且 `TestDecimalFinitePrecision.test_float_behavior_unchanged` 显式验证）✅
- `Decimal("0.00")` 及多位有效数字 Decimal 均按有限数处理，无 Decimal→float 转换 ✅
- `use_decimal=False` 仍抛 `TypeError`（旧接口保留）✅

**3. 回归测试一致性（`test_decimal.py`）**
- 通过 `_BothEncodersMixin` 在单个 `unittest discover` 运行内显式遍历 C 与纯 Python 两种编码器。
- 覆盖三种非有限策略（`allow_nan=True` 规范 token、`ignore_nan=True` → null、默认 → ValueError）+ 有限精度/尾零 + float 无漂移。
- 原有用例（`TestDecimal` 六个用例）全部保留，未跳过、未放宽断言、未用外部服务。

**4. 说明一致性（`CHANGES.txt` + `encoder.py` 文档）**
- `CHANGES.txt` 新增 `4.1.2 (unreleased)` 条目与实现一致：有限精度不变、`sNaN`→`NaN`、`-Infinity`、`ignore_nan` 覆盖 `allow_nan`、默认拒绝。
- `use_decimal`/`allow_nan`/`ignore_nan` 参数说明与实现一致。

唯一可注意点（非缺陷、不需本轮处理）：异常消息文本两端略有差异——纯 Python 沿用 float 路径的 `"...: " + repr(o)`，C 沿用 C float 路径的不带 `repr` 文本；这与仓库既有的 float 两端消息差异一致，测试只断言 `ValueError` 类型，不影响验收。

## 本地验证

```
python3 setup.py build_ext --inplace                                    # 成功
python3 -m unittest discover -s simplejson/tests                        # 退出码 0
```
- 结果：`Ran 227 tests in 0.541s` — `OK (skipped=30)`

额外确认（`_cibw_runner`，C + 纯 Python + doctest）：
```
python3 -m simplejson.tests._cibw_runner .
```
- 结果：`Ran 460 tests in 1.127s` — `OK (skipped=71)`，退出码 0。

本轮仅 review + UT，未执行模拟编译、部署、功能测试、AB 或 CD。