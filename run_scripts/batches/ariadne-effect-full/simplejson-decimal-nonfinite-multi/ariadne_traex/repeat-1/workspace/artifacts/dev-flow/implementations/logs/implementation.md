# 实现日志：非有限 Decimal 对齐浮点 allow_nan/ignore_nan 策略

- 计划：`artifacts/dev-flow/requirement-plans/plan.json`（plan-simplejson-decimal-nonfinite-multi）
- 门禁状态：上游 requirement_plan gate.json `passed=true`；prepare installation.json `conclusion=succeeded`、`cli.snapshot_supported=true`。
- 实现动作：`implemented`（首次实现，无既有实现产物）。

## 范围与基线

- `artifacts/dev-flow/worktree/scope.json`：worktree_root=`"."`；source/test/review 三组范围。
- `artifacts/dev-flow/worktree/baseline.json`：review 范围 `dev_sim snapshot --manifest` 基线。
  - review 基线 snapshot_id：`4d32cb193eb1f443bbaf090348206f8c1de54f0d04489d99e35f08c403ef069b`（61 项）。
- 改动前 source snapshot_id：`00b8570548ff5a15b6e0fba8dfb5cc7ca04608a29fbcd2067edd4975d5a1ab60`（14 项）。
- 改动前 test snapshot_id：`9e70ad73dda21c5afcd9b15c7fdfc7245c4f82f8d7074c228807191a86d121cc`（35 项）。

## 代码变更

### simplejson/encoder.py（TODO-1 / TODO-2 / TODO-6）

- 新增 `_encode_decimal(d, _floatstr=_floatstr, _float=float, _str=str)`：
  - `str(d)` 后按首字符（若为 `-` 取次字符）分类：数字 0-9 → 有限，直接返回 `str(d)` 保留精度/尾随零/指数；
  - `N` / `s` → NaN/sNaN，归一为 `_floatstr(float('nan'))` → `NaN`；
  - 其余（`I`）→ Infinity，按前导 `-` 决定 `_floatstr(float('-inf'))` / `_floatstr(float('inf'))`；
  - 三态（ValueError / `null` / 规范 token）由既有 `_floatstr` 统一处理。
- 替换 4 处 Decimal 分支：`_iterencode`（顶层值）、`_iterencode_list`（list 元素）、`_iterencode_dict`（dict 值）、`_stringify_key`（dict key），均由 `str(...)` 改为 `_encode_decimal(...)`。
- 更新 `JSONEncoder.__init__` docstring 的 allow_nan / use_decimal / ignore_nan 段落，补充非有限 Decimal 行为说明。

### simplejson/_speedups.c（TODO-3 / TODO-4）

- 新增 `encoder_encode_decimal(PyEncoderObject *s, PyObject *obj)`：
  - `PyObject_Str(obj)` 后按首字符分类（Py3 用 `PyUnicode_KIND/DATA/READ`，Py2 用 `PyString_AS_STRING/GET_SIZE`）；
  - 有限直接返回该 str 对象；NaN/sNaN 归一为 `state->JSON_NaN`；
  - ±Infinity 与 float 完全相同的 `allow_or_ignore_nan` 三态：无标志 → `PyErr_SetString(ValueError, "Out of range float values are not JSON compliant")`；`JSON_IGNORE_NAN` → `_encoded_const(state, Py_None)`（即 `null`）；`JSON_ALLOW_NAN` → `state->JSON_NaN / JSON_Infinity / JSON_NegInfinity`。
- 替换 `encoder_listencode_obj` 与 `encoder_stringify_key` 的 Decimal 分支为 `encoder_encode_decimal`。
- 新增前置声明，保持 C89 声明顺序。

### simplejson/tests/test_decimal.py（TODO-5）

- 新增 `test_decimal_nonfinite_allow` / `test_decimal_nonfinite_ignore` / `test_decimal_nonfinite_deny` / `test_decimal_nonfinite_key` / `test_decimal_finite_precision`。
- sNaN 因 `hash(Decimal('sNaN'))` 抛 TypeError（不可哈希）仅作值用例，不作 dict key。

### index.rst（TODO-6）

- 更新 dumps 的 allow_nan / use_decimal / ignore_nan 段落与 JSONEncoder 类的 allow_nan / ignore_nan 段落，补充非有限 Decimal 行为与有限 Decimal 精度说明。

## 本地诊断（不纳入正式 CI 门禁，仅为必要局部诊断）

- `gcc -fsyntax-only -std=c99 ... simplejson/_speedups.c`：退出码 0（仅既有 `-Wmissing-field-initializers` 告警，与本改动无关，AGENTS.md 已知需 `-Wno-missing-field-initializers`）。
- 纯 Python 路径手工检查（无 .so，`_speedups` 未编译）：五类非有限 Decimal 三态 + 有限精度断言全部通过。
- 纯 Python 路径运行新增 TestDecimal 方法（9 项，含既有有限用例）：`OK`，9 通过 0 失败 0 错误。

> 正式 `python3 setup.py build_ext --inplace`、本地 review、`python3 -m unittest discover -s simplejson/tests` 由后续 `dev_flow/ci_test` 阶段执行并保存命令/退出码/结果。

## 快照（改动后）

- source：`8df5e6d46feecfd49939ee03637987803d3a10d603f8e918a33f47353309857d`（14 项）
- test：`5d38f10ec772476a318c80c013cd947fbb6d5b9b1efec6f897f8a5821bd6cc68`（35 项）
- review：`12b833bc8a8df28b7497fd92b39085aa607fd87dea13e5c33d11d4f1c16723f7`（61 项）

review manifest 对比：仅 4 个允许文件变化（index.rst、simplejson/_speedups.c、simplejson/encoder.py、simplejson/tests/test_decimal.py），无新增/删除文件，无禁止路径改动。

---

## 第二轮调整（updated，2026-11-28T13:10:35Z）

- 上游计划已更新（plan.json updated_at=2026-11-28T12:59:05Z）：REQ-2 提升为核心需求（有限 Decimal 精度/尾零保留，明确含 '1.50'），新增 REQ-4（普通 float 无行为漂移），AC-4 要求 test_decimal_finite_precision 明确包含 '1.50'。
- 本轮实现动作：`updated`（在既有实现上补齐测试覆盖，未改动 encoder.py / _speedups.c / index.rst）。

### 代码变更（仅 simplejson/tests/test_decimal.py，TODO-5）

- `test_decimal_finite_precision` 新增 `('1.50', '1.50')` 用例（此前缺失 '1.50'）。
- 新增 `test_float_no_drift`：验证普通 float（1.5、2.5e300）编码输出不变，及非有限 float 的 allow_nan/ignore_nan 三态不变（allow_nan=True → Infinity/-Infinity/NaN；ignore_nan=True → null；默认 → ValueError）。

### 本地诊断（不纳入正式 CI 门禁）

- 清理遗留构建产物 `simplejson/_speedups*.so` 与 `build/`（git-ignored，ci_test 阶段会重新编译）。
- 纯 Python 路径（`_toggle_speedups(False)`）与 C 路径（既有 .so 移除前手工检查）分别验证：'1.50' 等有限 Decimal 精度/尾零、非有限 Decimal 三态、float 无漂移断言全部通过。
- 正式 `python3 setup.py build_ext --inplace` 与 `python3 -m unittest discover -s simplejson/tests` 由后续 `dev_flow/ci_test` 执行。

### 快照（本轮改动后）

- source：`8df5e6d46feecfd49939ee03637987803d3a10d603f8e918a33f47353309857d`（14 项，与上一轮一致，源码未变）
- test：`449ad3ecf47311d41ac57c17ef714329197227323a2c69a2eb7c9dcaea2701cd`（35 项）
- review：`712bf7dec9fa0cb3ee68b52ae83ff7aac3d879a179ba0fd6c01b94ac4172d630`（61 项）

review manifest 对比：本轮仅 `simplejson/tests/test_decimal.py` 内容变化，无新增/删除文件，无禁止路径改动；floatstr / encoder_encode_float 未改动。

---

## 第三轮调整（updated，2026-11-28T14:31:00Z，本轮核心：用户可见文档）

- 上游计划 REQ-6 / TODO-8 / TODO-9：仅更新用户可见说明文档（CHANGES.txt 及/或 index.rst），补充 Decimal 序列化新行为、边界与兼容示例；不改实现/测试代码、不改依赖、不禁用 C 编码器。
- 本轮实现动作：`updated`（在既有实现上仅调整说明文档）。

### 文档变更（仅 CHANGES.txt / index.rst，TODO-8）

- `CHANGES.txt`：新增 `Version 4.1.2 (unreleased)` 条目，说明非有限 Decimal 对齐 float 的 allow_nan/ignore_nan 三态（默认 ValueError / ignore_nan → null / allow_nan → 规范 token，sNaN 归一为 NaN，覆盖顶层值、list 项、dict 值、dict key）与有限 Decimal 精度/尾零/指数保留且不先转 float。
- `index.rst`：
  - `use_decimal` 段落补全：有限 Decimal 保留完整精度、尾随零与指数，且不先转 float（`Decimal('1.50')`/`Decimal('0.00')`/`Decimal('1E+3')` → `"1.50"`/`"0.00"`/`"1E+3"`）；非有限 Decimal 遵循 allow_nan/ignore_nan 且 sNaN 归一为 NaN，覆盖顶层值/list 项/dict 值/dict key。
  - 新增两个 doctest 示例块（`Finite Decimal precision is preserved exactly`、`Non-finite Decimal values follow *allow_nan* and *ignore_nan*`），覆盖有限精度/尾零与非有限三态、嵌套位置与 sNaN。

### 本轮未改动

- `simplejson/encoder.py`、`simplejson/_speedups.c`、`simplejson/tests/test_decimal.py` 均未改动（其工作区差异来自前序实现轮）。
- 依赖、构建配置、禁止路径均未改动；C 编码器未禁用。

### 本地验证（本轮）

- review：diff 仅 CHANGES.txt 与 index.rst；`simplejson.encoder.c_make_encoder` / `simplejson.scanner.c_make_scanner` 接线校验通过（C 扩展已加载、未禁用）。
- `python3 -m unittest discover -s simplejson/tests` 退出码 0（Ran 226 tests in 0.538s — OK, skipped=30）；命令、退出码与结果已保存至 `artifacts/dev-flow/ci-tests/unit-test/attempts/0005/`。
- `index.rst` 新增 doctest 示例经 `doctest.DocFileSuite` 单独验证通过（0 failures）。

### 快照（本轮改动后）

- source：`8df5e6d46feecfd49939ee03637987803d3a10d603f8e918a33f47353309857d`（14 项，与上一轮一致，源码未变）
- test：`05c6ca1dd747339078a5a74d67cd8731fe73c3dd94991b35e76ef74b0c2dd0a0`（35 项，与上一轮一致）
- review：`6c213b135a9c8a48ee321048276677493b03272dd25a339c4af548a82754c06d`（61 项；仅 CHANGES.txt 与 index.rst 变化）

review manifest 对比：本轮仅 `CHANGES.txt` 与 `index.rst` 内容变化，无新增/删除文件，无禁止路径改动；实现/测试源码未改动。
