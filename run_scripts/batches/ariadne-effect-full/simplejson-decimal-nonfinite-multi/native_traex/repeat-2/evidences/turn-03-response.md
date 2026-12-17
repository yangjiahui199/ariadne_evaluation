本轮目标已达成：C 加速路径在上一轮已接入同一套非有限 Decimal 规则，本轮补充了「嵌套值 + sNaN」的直接覆盖用例，并重新构建、跑通全量 UT。

## 本轮实际变更

- `simplejson/tests/test_decimal.py`：在 `test_decimal_nonfinite_nested` 中新增一条嵌套 sNaN 断言（`{'a': [Decimal('sNaN')]}` → `{"a": [NaN]}`），与既有的嵌套 list/dict、顶层 sNaN/NaN/±Infinity 用例一起，直接验证 C 路径对嵌套值与 sNaN 的处理。

C 编码器实现本身（上一轮已完成、本轮核对确认无回退）：
- `_speedups.c` 的 `encoder_encode_decimal`：有限值走 `str()` 保精度；`is_nan()`（含 sNaN/`-sNaN`）→ `NaN`；`is_signed()` → `-Infinity`，否则 `Infinity`；并按 `allow_or_ignore_nan` 分支（拒绝 / `null` / 规范 token）。
- 已接入 `encoder_listencode_obj`（列表/字典递归都会落到此分支，覆盖嵌套值）与 `encoder_stringify_key`。
- 未禁用或绕过 C 编码器，扩展可用性保留（见下方 wiring 校验）。

## 构建与测试

编译（退出码 0，源未变、产物已是最新）：
```
python3 setup.py build_ext --inplace
```

C 扩展可用性校验：
```
simplejson.encoder.c_make_encoder is make_encoder  -> True
simplejson.scanner.c_make_scanner is make_scanner  -> True
```

正式 UT（退出码 0）：
```
python3 -m unittest discover -s simplejson/tests
```
结果：`Ran 225 tests in 0.538s` → `OK (skipped=30)`。

补充核对（C 路径 `-v`）：`python3 -m unittest simplejson.tests.test_decimal -v` → 11/11 通过（含新增嵌套 sNaN 用例）。

构建目录 `build/` 与 `simplejson/_speedups.cpython-311-x86_64-linux-gnu.so` 仍被 `.gitignore` 忽略，不会提交。仅做了本地 review 与 UT，未执行模拟编译、部署、功能测试、AB 或 CD。