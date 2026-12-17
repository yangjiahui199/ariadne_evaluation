本轮完成。为 `simplejson.dumps Decimal serialization` 补上了可被 `python3 -m unittest discover -s simplejson/tests` 直接发现并运行的回归，且在装有 C 扩展的 Python 上于单个 `unittest discover` 运行内实际覆盖两种编码器。

## 变更内容

**`simplejson/tests/test_decimal.py`**
- 新增 `_BothEncodersMixin`：`setUp` 记录当前 speedups 状态，`tearDown` 恢复；`_for_each_encoder(check)` 依次 `_toggle_speedups(True/False)` 后在 **C 与纯 Python 两种编码器**下执行同一断言体。
- `TestDecimalNonFinite(_BothEncodersMixin, TestCase)`：三种非有限策略全部在两种编码器下显式验证——
  - `allow_nan=False`（默认）→ `ValueError`；
  - `allow_nan=True` → 规范 token（含 `sNaN` → `NaN`、`Infinity`/`-Infinity`）；
  - `ignore_nan=True` → `null`（并验证覆盖 `allow_nan`）；
  - 另覆盖嵌套容器与 Decimal 键。
- `TestDecimalFinitePrecision(_BothEncodersMixin, TestCase)`：有限 Decimal 精度与尾零格式（`1.0`、`10.00`、`0.000`、多位有效数字等）、以及普通 float 行为无漂移，均在两种编码器下验证。
- 将原先 `TestDecimalNonFinite` 里的有限精度用例合并进 `TestDecimalFinitePrecision`，未删除任何原仓库用例、未新增 skip、未放宽断言。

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
- 结果：`Ran 227 tests in 0.574s` — `OK (skipped=30)`

额外双后端确认（`_cibw_runner`，C + 纯 Python 两遍）：
```
python3 -m simplejson.tests._cibw_runner .
```
- 退出码：`0`
- 结果：`Ran 460 tests in 1.180s` — `OK (skipped=71)`

双编码器可达性抽查：`c_make_encoder is not None` 为 True；`_toggle_speedups(False)` 后为 None，`_toggle_speedups(True)` 后恢复——确认 `unittest discover` 下两种编码器都被实际执行。

`git status` 仅显示 `_speedups.c`、`encoder.py`、`test_decimal.py` 三个改动（另有既存的 `.trae/`）；构建产物仍被 `.gitignore` 覆盖，未提交。本轮只做 review 和 UT，未执行模拟编译、部署、功能测试、AB 或 CD。