# 复核累计交付：simplejson.dumps Decimal serialization

- 复核时间: 2026-11-28T15:54:00Z
- plan_action: reused（本轮只 review + UT，未新增需求/约束，未改动实现）

## 复核结论

未发现缺陷。已完成的改动、边界、回归测试与说明相互一致，无需为这一轮制造新功能或改动。

## 实际变更 review（git diff）

1. `simplejson/encoder.py`
   - 新增 `decimalstr` 辅助函数，镜像 `floatstr` 的非有限处理：`is_nan()`→`NaN`、`is_infinite()`→按 `is_signed()` 输出 `-Infinity`/`Infinity`，有限值直接 `str(o)` 保留精度与尾零（未做 float 转换）；随后套用 `ignore_nan`/`allow_nan`（ignore 输出 `null`、默认抛 `ValueError`、allow 输出规范 token）。
   - 在 `_iterencode_list`、`_iterencode_dict`、`_iterencode` 顶层与 `_stringify_key` 的 Decimal 分支由 `str(...)` 改为 `_decimalstr(...)`。
   - `_make_iterencode` 签名与调用点同步增加 `_decimalstr` 参数（参数顺序一致）。
   - `allow_nan`/`ignore_nan` docstring 补充「非有限 Decimal 在 use_decimal 下同样受控」。
   - 结论：sNaN/-NaN 归一化为 NaN、-Infinity 走 is_signed、有限 Decimal 未先转 float，与需求一致。

2. `simplejson/_speedups.c`
   - 新增 `encoder_encode_decimal`，镜像 `encoder_encode_float`：`is_nan`→`JSON_NaN`，`is_infinite`→按 `is_signed`→`JSON_NegInfinity`/`JSON_Infinity`，有限值 `PyObject_Str`；非有限时 `!allow_or_ignore_nan`→ValueError、`JSON_IGNORE_NAN`→`_encoded_const(Py_None)`（null）、否则返回对应常量。
   - `encoder_stringify_key` 与 `encoder_listencode_obj` 的 Decimal 分支由 `PyObject_Str` 改为 `encoder_encode_decimal`。
   - 复核 `allow_or_ignore_nan` 语义：构造时 `ignore_nan`→`JSON_IGNORE_NAN`(2)、`allow_nan`→`JSON_ALLOW_NAN`(1)，与 `encoder_encode_float` 一致；ignore 覆盖 allow 正确。
   - 结论：与纯 Python 后端行为一致，未修改 float 路径 `encoder_encode_float`。

3. `simplejson/tests/test_decimal.py`
   - `NUMS` 增加 `"0.00"`（有限尾零精度）。
   - 新增 `NON_FINITE`（NaN/sNaN/-NaN/Infinity/-Infinity）、`KEY_NON_FINITE`（不含 sNaN，因 signaling NaN 不可哈希，注释已说明）、`NON_FINITE_TOKEN`（sNaN/-NaN 归一化为 NaN）。
   - 新增 5 个 `test_*` 用例：allow / ignore（含 ignore 覆盖 allow）/ deny（默认与 allow_nan=False）/ nested（list+dict，含三种策略）/ key（dict 键，含三种策略）。均继承 `unittest.TestCase`、以 `test_` 命名，可被 discover 发现。
   - 未跳过旧用例、未放松断言、无外部服务依赖。

4. 说明文档
   - `CHANGES.txt`：新增 `Version 4.1.2 (unreleased)` 条目，写清非有限 Decimal 的 allow_nan/ignore_nan 三种行为、嵌套值与键、有限 Decimal 精度不变（str(d)、不做 float 转换），并给出兼容例子（0.00→"0.00"、NaN×allow_nan/ignore_nan/默认）。
   - `index.rst`：allow_nan / use_decimal / ignore_nan 段落补充非有限 Decimal 受控说明。
   - 结论：说明与实际实现一致，未宣称未实现功能。

## 构建与接线核验

- 构建命令: `python3 setup.py build_ext --inplace`，退出码 0，生成 `simplejson/_speedups.cpython-311-x86_64-linux-gnu.so`。
- 接线检查（AGENTS.md 要求保留）:
  - `simplejson.encoder.c_make_encoder is make_encoder` → True
  - `simplejson.scanner.c_make_scanner is make_scanner` → True
  - `c_make_encoder is not None` → True（默认 C 加速路径生效，未回退）

## 单元测试

- 命令: `python3 -m unittest discover -s simplejson/tests`
- 退出码: 0
- 结果: `Ran 225 tests in 0.517s` / `OK (skipped=30)`
- 完整输出: `artifacts/dev-flow/requirement-plans/logs/ut-discover.out`

## 双后端一致性 sanity check（C vs 纯 Python）

- C 路径（默认）与纯 Python（`_toggle_speedups(False)`）对有限精度（`Decimal("0.00")`→"0.00"、`1.10`→"1.10"、高精度值）与五种非有限值 ×（allow_nan=True 输出 token / ignore_nan=True 输出 null / 默认抛 ValueError）以及嵌套值，行为一致，sanity check 退出码 0。

## 本轮范围

仅 review + 本地 UT；未执行模拟编译/部署/功能测试，未执行 AB 或 CD。
