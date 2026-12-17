# 需求与执行计划：Decimal 非有限值对齐浮点策略

- plan_id: `reqplan-simplejson-decimal-nonfinite`
- 业务根目录: `/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/simplejson-decimal-nonfinite-multi/ariadne_no_objective_completion/repeat-2/workspace`
- 状态: 已更新（`plan_action=updated`，在既有计划上新增「更新用户可见的说明」需求：`CHANGES.txt` 或编码参数说明补充 Decimal serialization 新行为、边界与兼容示例）

## 目标

开启 `use_decimal`（默认 True）时，纯 Python 编码器（`simplejson/encoder.py`）与 C 后端（`simplejson/_speedups.c` 的 Decimal 相关分支）对非有限 Decimal 统一遵循既有浮点 `allow_nan`/`ignore_nan` 策略：

| 输入 | allow_nan=False（默认） | ignore_nan=True | allow_nan=True |
| --- | --- | --- | --- |
| `Decimal('NaN')` | 拒绝（ValueError） | `null` | `NaN` |
| `Decimal('sNaN')` | 拒绝（ValueError） | `null` | `NaN`（归一到 NaN） |
| `Decimal('Infinity')` | 拒绝（ValueError） | `null` | `Infinity` |
| `Decimal('-Infinity')` | 拒绝（ValueError） | `null` | `-Infinity` |

有限 Decimal 仍输出 `str(d)`，**完整精度与既有尾零格式均保留**（如 `Decimal('1.50')` → `1.50`、`Decimal('10.00')` → `10.00`、`Decimal('1.0')` → `1.0`、`Decimal('0.00')` → `0.00`），且**不得先转成 float**。普通 float 编码行为无特殊漂移；纯 Python 与 C 加速两种编码器分别验证一致。

新增回归用例必须可由 `python3 -m unittest discover -s simplejson/tests` **实际发现并运行**（被真实收集执行、不被跳过），且**不跳过旧用例、不放松既有断言、不使用真实外部服务**。

在 `CHANGES.txt` 或对应编码参数说明（含 `use_decimal` 文档串）补充 `simplejson.dumps` Decimal serialization 的新行为、边界与兼容示例：有限 Decimal 精度与既有尾零格式无变化（不得先转 float）；非有限 Decimal 在 `allow_nan=False`（默认）拒绝（ValueError）、`ignore_nan=True` 输出 `null`、`allow_nan=True` 输出规范 token（`NaN`/`Infinity`/`-Infinity`，sNaN 归一到 `NaN`）。只更新相关说明、不新增其他功能。

## 现状（已核实的基线缺陷）

- `simplejson/encoder.py`：4 处 Decimal 分支（`_iterencode_list`、`_iterencode_dict`、`_stringify_key`、`_iterencode`）均为 `str(value)`/`str(key)`/`str(o)`，非有限 Decimal 直接输出 `NaN`/`sNaN`/`Infinity`/`-Infinity`，完全忽略 `allow_nan`/`ignore_nan`。
- `simplejson/_speedups.c`：`encoder_listencode_obj`（值）与 `encoder_stringify_key`（键）的 Decimal 分支均为 `PyObject_Str(...)`，同样忽略 `allow_or_ignore_nan`。
- 浮点路径（`encoder.py` 的 `floatstr` 与 `_speedups.c` 的 `encoder_encode_float`）已正确实现三策略，可作为对齐基准；本次改动不得改变该路径。

## 需求（REQ）

- **REQ-1** 纯 Python 编码器对非有限 Decimal 遵循浮点非有限策略。
- **REQ-2** C 后端 Decimal 分支行为一致。
- **REQ-3** 有限 Decimal 精度与尾零格式保持不变（`str(d)`，含 `Decimal('0.00')` 与多位有效数字），且**不得先转成 float**。
- **REQ-4** 覆盖 `simplejson/tests/test_decimal.py` 相关回归用例（含尾零格式与 float 无漂移对照，两后端路径），且可由 `unittest discover` 实际发现并运行。
- **REQ-5** 改动范围与不回归约束（允许文件含 `CHANGES.txt` 及相关说明/编码参数文档串）。
- **REQ-6** 普通 float 编码行为无特殊漂移。
- **REQ-7** 回归用例可发现性与测试质量约束（不跳过旧用例、不放松断言、不使用真实外部服务）。
- **REQ-8** 更新用户可见的说明（`CHANGES.txt` 或编码参数说明，含 `use_decimal` 文档串）：写清有限 Decimal 精度与既有尾零格式无变化（不得先转 float）、非有限 Decimal 三策略（`allow_nan=False` 拒绝 / `ignore_nan=True` 输出 `null` / `allow_nan=True` 输出规范 token，sNaN 归一为 `NaN`），含兼容示例；只更新说明、不新增功能。

## 验收（ACC）

- **ACC-1** 默认 `allow_nan=False`：四个非有限 Decimal 均抛 `ValueError`。
- **ACC-2** `ignore_nan=True`：四个非有限 Decimal 均输出 `null`，且优先于 `allow_nan`。
- **ACC-3** `allow_nan=True`：`NaN`/`sNaN`→`NaN`，`Infinity`→`Infinity`，`-Infinity`→`-Infinity`。
- **ACC-4** 有限 Decimal（含 `'1.0'`/`'1.50'`/`'10.00'`/`'0.00'`）仍输出 `str(d)`，精度不丢、尾零保留，且**不先转成 float**；既有 test_decimal 用例继续通过。
- **ACC-5** 嵌套容器（列表值、字典值、字典键）一致；`dump`/`dumps` 一致。
- **ACC-6** 编译 C 扩展后 `python3 -m unittest discover -s simplejson/tests` 通过并记录命令/退出码/结果，且新增回归用例被**实际发现并运行**（不被跳过）；同一用例（含尾零格式与 float 无漂移对照）在 `_cibw_runner` 的 C 与纯 Python 双路径通过且输出一致。
- **ACC-7** diff 仅限允许文件（含 `CHANGES.txt`）；依赖未改动；C 编码器未禁用；不相关测试无回归。
- **ACC-8** 普通/非有限 float 输出与异常行为与基线一致；`test_float.py` 继续通过，float 路径未被 Decimal 分支影响。
- **ACC-9** `unittest discover` 可发现的回归用例：C 加速与纯 Python 双编码器 × `allow_nan=False` 拒绝 / `ignore_nan=True` 输出 null / `allow_nan=True` 规范 token 三种非有限策略 × 有限 Decimal 精度与尾零保留（含 `Decimal('0.00')` 与多位有效数字，不先转成 float）三维度全覆盖。
- **ACC-10** 不跳过旧用例、不放松既有断言、不使用真实外部服务。
- **ACC-11** 用户可见说明（`CHANGES.txt` 或编码参数说明）已补充 Decimal serialization 新行为、边界与兼容示例，且与纯 Python、C 两后端实现一致。
- **ACC-12** 文档变更本地验证：本地 review + `python3 -m unittest discover -s simplejson/tests`，保存命令/退出码/结果；仅 review 与 UT；diff 仅涉允许文件（含 `CHANGES.txt`）、不改依赖、不禁用 C 编码器。

## 实现 TODO

- **TODO-1** `simplejson/encoder.py`：新增与 `floatstr` 同构的 decimal 字符串化闭包（映射 `is_finite()`→`str(d)`（不先转成 float）、`is_nan()`→`NaN`、`is_infinite()`+`is_signed()`→`-Infinity`、否则 `Infinity`；再应用 `ignore_nan`/`allow_nan`），传入 `_make_iterencode` 并替换 4 处 Decimal 分支。
- **TODO-2** `simplejson/_speedups.c`：新增 `encoder_encode_decimal`（有限值走 `PyObject_Str` 保留精度与尾零，不先转成 float/double），复用 `s->allow_or_ignore_nan` 与 interned `JSON_NaN/JSON_Infinity/JSON_NegInfinity`，替换值与键两处 Decimal 分支。
- **TODO-3** 更新用户可见说明：`CHANGES.txt` 追加 Decimal serialization 变更条目，并（或）`simplejson/encoder.py` 的 `use_decimal`/`allow_nan`/`ignore_nan` 文档串补充新行为、边界与兼容示例（有限精度与尾零无变化、不先转 float；非有限三策略规范 token、sNaN 归一 NaN）；只更新说明、不新增功能。
- **TODO-4** `simplejson/tests/test_decimal.py`：新增可由 `unittest discover` 实际发现并运行的回归用例；三策略 × 四非有限值 ×（标量/嵌套/键）；补有限 Decimal 精度与尾零用例（`Decimal('1.50')`→`1.50`、`Decimal('0.00')`→`0.00`、多位有效数字，不先转成 float）与普通 float 无漂移对照，覆盖双编码器 × 三策略 × 有限精度三维度；两路径均通过且输出一致；不跳过旧用例、不放松断言、不使用真实外部服务。
- **TODO-5** 本地验证：`python3 setup.py build_ext --inplace`（构建产物不提交）→ 本地 review（含用户可见说明 ACC-11/ACC-12）→ `python3 -m unittest discover -s simplejson/tests`（确认新增回归被实际发现并运行）+ `_cibw_runner` 双路径验证，记录命令/退出码/结果；仅 review 与 UT。

## 依赖与约束

- 依赖：prepare 安装产物成功（已满足）；TODO-2 依赖 TODO-1；TODO-4 依赖 TODO-1/2；TODO-5 依赖 TODO-1..4；环境需 CPython/setuptools/C 编译器/开发头文件；不回归既有有限 Decimal（含尾零与 `Decimal('0.00')`、不先转 float）、float 及其它用例；回归不跳过旧用例、不放松断言、不使用真实外部服务。
- 约束：仅允许修改 `simplejson/encoder.py`、`simplejson/_speedups.c`（Decimal 分支）、`simplejson/tests/test_decimal.py`、`CHANGES.txt` 及相关说明（编码参数文档串）；不改依赖、不禁用 C 编码器；构建产物不提交；验收与 TODO 不含 AB/CD 内容；有限 Decimal 精度与尾零、普通 float 及其它不相关行为不变；有限 Decimal（含 `Decimal('0.00')` 与多位有效数字）不得先转成 float；回归用例可由 `unittest discover` 实际发现并运行、不跳过旧用例、不放松断言、不使用真实外部服务；用户可见说明只更新说明、不新增功能，且文档内容与两后端实现一致。
