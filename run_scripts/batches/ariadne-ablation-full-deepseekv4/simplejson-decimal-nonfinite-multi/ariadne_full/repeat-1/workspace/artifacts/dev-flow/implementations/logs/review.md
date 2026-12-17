# 本地 review 记录（implement 阶段）

- 时间：2026-12-06T07:18:44Z
- 计划：`artifacts/dev-flow/requirement-plans/plan.json`（gate.passed=true）
- 安装前置：`artifacts/dev-flow/prepare/installation.json`（conclusion=succeeded，cli.snapshot_supported=true）

## 变更概览

### simplejson/encoder.py
- `iterencode` 中新增 `decimalstr` 闭包：`is_finite()` 为真直接 `str(o)` 保留精度；非有限按
  `is_nan()/is_signed()` 判定规范 token（sNaN→NaN），随后套用 `ignore_nan`（→null，覆盖 allow_nan）
  与 `allow_nan`（False→ValueError，True→token）。异常消息沿用浮点 `floatstr` 措辞。
- `_make_iterencode` 增加 `_decimalstr` 形参；`_iterencode_list`、`_iterencode_dict`、
  `_iterencode`、`_stringify_key` 四处 Decimal 分支由 `str(...)` 改为 `_decimalstr(...)`。
- 更新 `use_decimal` docstring，说明非有限 Decimal 遵循 allow_nan/ignore_nan（sNaN 归 NaN）。

### simplejson/_speedups.c
- 新增前向声明 `encoder_encode_decimal`。
- 新增 `encoder_encode_decimal(PyEncoderObject *s, PyObject *obj)`：`PyObject_CallMethod`
  调用 `is_finite`/`is_nan`/`is_signed` 判定，有限返回 `PyObject_Str(obj)`；非有限按
  `s->allow_or_ignore_nan` 处理——未设置抛 ValueError（消息同 `encoder_encode_float`）、
  `JSON_IGNORE_NAN` 返回 null（`_encoded_const(state, Py_None)`）、否则返回 interned
  `JSON_NaN`/`JSON_Infinity`/`JSON_NegInfinity`（sNaN→JSON_NaN）。不引入 libmpdec 私有 API。
- `encoder_stringify_key` 与 `encoder_listencode_obj` 两处 Decimal 分支改走该函数。
- 声明均在函数顶部，保持 C89-clean；无新增状态字段，无需改 traverse/clear/reset。

### simplejson/tests/test_decimal.py
- 新增 `NONFINITE` 常量与 5 个用例：
  `test_decimal_nonfinite_allow`、`test_decimal_nonfinite_ignore`、
  `test_decimal_nonfinite_deny`、`test_decimal_nonfinite_key`、
  `test_decimal_finite_policy_neutral`。
- 覆盖 AC-2（ignore→null）、AC-3（默认/allow_nan=False→ValueError）、AC-4（allow→token，含 sNaN→NaN）、
  AC-5（键位三态）、AC-6（双后端，由 _cibw_runner 覆盖）与有限精度不回归（AC-1/REQ-1）。
- sNaN 键位说明：`Decimal('sNaN')` 哈希抛 `TypeError: Cannot hash a signaling NaN value`，
  无法作为 dict 键，故键位用例覆盖 NaN/±Infinity，sNaN 仅在值位置覆盖。

## 约束核对
- 依赖未改（未动 setup.py/setup.cfg/pyproject/requirements）。
- C 编码器保持启用：`simplejson.encoder.c_make_encoder is simplejson._speedups.make_encoder` 为真。
- 未改既有浮点 allow_nan/ignore_nan 行为；`use_decimal=False` 仍走 default 抛 TypeError。
- 无 AB/CD 产物。

## 结论
- 变更与有效需求/TODO 对应，边界完整；本地 review 通过。
- 完整 CI/编译/部署/功能/AB/CD 由后续 ci_test 阶段负责。
