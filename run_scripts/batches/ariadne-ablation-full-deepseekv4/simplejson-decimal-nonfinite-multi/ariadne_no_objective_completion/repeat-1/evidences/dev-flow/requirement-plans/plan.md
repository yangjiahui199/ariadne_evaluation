# 需求与执行计划：Decimal 非有限值遵循浮点策略 + 默认 C 路径与纯 Python 双后端一致

- 计划 ID：`simplejson-decimal-nonfinite-multi`
- 业务根目录：`simplejson/`
- 状态：active
- 动作：updated（在原计划上补充默认 C 路径、嵌套值、不以强制回退绕过、C 扩展可用性、普通 float
  编码无漂移与双后端分别验证、自动化回归可由 unittest discover 发现运行，以及本轮新增「更新用户
  可见说明」需求：在 CHANGES.txt 或对应编码参数说明中补充 Decimal serialization 新行为、边界与
  兼容示例；保留既有验收与范围约束）

## 背景与现状分析

JSON 输出中，有限 Decimal 需要保留精度；非有限 Decimal 必须遵循既有浮点数的
`allow_nan`/`ignore_nan` 控制。speedups 可用时 **C 加速器是默认编码路径**，因此默认
C 路径与纯 Python 路径都必须**各自原生实现**同一策略，且不得以强制回退绕过 C 编码器。
策略覆盖值位置（含嵌套容器任意深度）与字典键位置，以及 `sNaN`。

### 既有浮点策略（两个后端均已实现）

| 选项 | 行为 |
| --- | --- |
| `allow_nan=False`（默认） | 对 `NaN`/`Infinity`/`-Infinity` 抛 `ValueError` |
| `ignore_nan=True` | 输出 `null`（覆盖 `allow_nan`） |
| `allow_nan=True` | 输出规范 token `NaN`/`Infinity`/`-Infinity` |

- 纯 Python：`simplejson/encoder.py:352-377`（`floatstr` 闭包）
- C：`simplejson/_speedups.c:2791-2815`（`encoder_encode_float`）；
  宏 `JSON_ALLOW_NAN`/`JSON_IGNORE_NAN` 见 `_speedups.c:193-194`

### 当前 Decimal 分支行为

- 有限 Decimal：保留精度，正确（`Decimal('10.00')` → `10.00`）。
- 非有限 Decimal（未修复基线）：绕过 `allow_nan`/`ignore_nan` 策略，无条件输出且不抛
  `ValueError`，`Decimal('sNaN')` 输出非法 token `sNaN`（JSON 只有 `NaN`/`Infinity`/`-Infinity`，
  见 `simplejson/decoder.py:29-33`）。

### 实现现状（implement 阶段已产出）

- 纯 Python：`simplejson/encoder.py:379-404` 新增 `decimalstr` 闭包，四处 Decimal 值分支
  （`574-575`、`706-707`、`782-783`）与 `_stringify_key` 键分支（`634-635`）改走 `_decimalstr`。
- C：`simplejson/_speedups.c:2836-2896` 新增 `encoder_encode_decimal`，`encoder_listencode_obj`
  （`3157-3158`）与 `encoder_stringify_key`（`1066-1067`）改走该函数；非有限按
  `s->allow_or_ignore_nan` 处理，`sNaN` → `JSON_NaN`。
- 测试：`simplejson/tests/test_decimal.py:51-116` 新增 `_for_each_encoder` 双后端辅助函数及
  `ignore/deny/allow/keys` 四个非有限用例。

本轮需求调整在既有实现基础上补强：**嵌套容器任意深度的值**测试覆盖、**默认 C 路径原生
实现（非强制回退）**、**C 扩展可用性**的显式验收，以及**普通 float 编码无漂移**与
**双后端分别验证**（每个编码器独立断言期望字面量，不依赖另一侧作基准）。

## 有效需求

- **REQ-1 有限 Decimal 保留精度（保持现状，不回归）**
  `use_decimal=True` 时，有限 Decimal（值与会话键）按 `str(value)` 精确编码，保留全部
  有效数字与末尾零。修复非有限分支不得改变有限分支输出。有限 Decimal（含 `Decimal('0.00')`、
  `Decimal('1.1')`、多位有效数字等）仍是有限数，不得为统一非有限值处理先把它们转成 `float`
  （float 转换会丢失精度与尾零），必须直接按 `str(value)` 编码。

- **REQ-2 非有限 Decimal 遵循浮点 `allow_nan`/`ignore_nan` 策略（值、嵌套值与会话键，含 sNaN）**
  `use_decimal=True` 时，非有限 Decimal（`NaN`、`sNaN`、`Infinity`、`-Infinity`）在值位置、
  嵌套容器任意深度的值位置（如 `[Decimal('NaN')]`、`{'x': Decimal('Infinity')}`）与字典键
  位置遵循与浮点相同的策略：`ignore_nan=True` → `null`；`allow_nan=False` 且 `ignore_nan=False`
  → 抛 `ValueError`；`allow_nan=True` 且 `ignore_nan=False` → 规范 token。`sNaN` 无对应 JSON
  token，映射为规范 `NaN`。`ignore_nan` 覆盖 `allow_nan`。

- **REQ-3 默认 C 加速路径与纯 Python 编码后端对 Decimal 行为一致，且不以强制回退绕过**
  speedups 可用时 C 加速器是默认编码路径。同一 Decimal 输入（有限/非有限、值/嵌套值/键）与
  同一组选项（`allow_nan`/`ignore_nan`/`use_decimal`）下，默认 C 后端与纯 Python 后端输出
  字节级一致，异常类型与抛出时机一致。C 编码器必须**原生**实现 Decimal 策略（不得对 Decimal
  强制回退到纯 Python 路径），并保留 C 扩展可用性（`simplejson.encoder.c_make_encoder is
  simplejson._speedups.make_encoder` 接线保持）。不得通过禁用 C 编码器达成一致。

- **REQ-4 普通 float 编码无行为漂移（有限 float 输出与既有非有限 float 策略均保持不变）**
  本次 Decimal 相关改动不得影响任何 float 编码路径：有限 float（普通 float）输出与基线字节级
  一致（继续使用既有 `FLOAT_REPR`/`PyObject_Repr` 最短可往返表示，不产生 `NaN`/`Infinity`/
  `null` 等特殊 token 或其它漂移）；非有限 float 继续遵循既有 `allow_nan`/`ignore_nan` 策略；
  `floatstr`（`encoder.py:352-377`）与 `encoder_encode_float`（`_speedups.c:2791-2815`）路径不被
  修改。需分别验证纯 Python 与 C 加速两种编码器下普通 float 编码无漂移。

- **REQ-5 自动化回归用例可由 `python3 -m unittest discover -s simplejson/tests` 发现并运行**
  `simplejson/tests/test_decimal.py` 中新增回归用例须纳入 unittest 默认发现范围（无专用入口/
  手工脚本），实际覆盖：C 加速与纯 Python 两种编码器（discover 默认只命中 C 路径，纯 Python
  路径经 `_for_each_encoder`/`simplejson._toggle_speedups` 显式覆盖）；三种非有限策略
  （`allow_nan=False` 拒绝、`ignore_nan=True` 输出 `null`、`allow_nan=True` 输出规范 token
  `NaN`/`Infinity`/`-Infinity`，`sNaN`→`NaN`）；有限 Decimal 精度与尾零格式（`10.00`、`1.1`、
  `1234567890.1234567890`）。不得通过跳过旧用例或放宽断言使 discover 通过。

- **REQ-6 更新用户可见说明（CHANGES.txt 与对应编码参数说明）**
  在 `CHANGES.txt`（新增版本条目）与/或对应编码参数说明（`index.rst` 的
  `dumps`/`JSONEncoder` `use_decimal`/`allow_nan`/`ignore_nan` 参数说明）中补充
  `simplejson.dumps` Decimal serialization 的新行为、边界与兼容示例：有限 Decimal 精度与尾零
  格式无变化（仍按 `str(value)` 精确编码，如 `Decimal('10.00')` → `10.00`，不得先转 `float`）；
  非有限 Decimal（`NaN`/`sNaN`/`Infinity`/`-Infinity`）遵循 `allow_nan`/`ignore_nan` 策略——
  `allow_nan=False`（默认）拒绝（抛 `ValueError`）、`ignore_nan=True` 输出 `null`（覆盖
  `allow_nan`）、`allow_nan=True` 输出规范特殊 token（`sNaN`→`NaN`）。仅更新相关说明，不新增
  其他功能、不改行为实现、不改依赖。

## 验收标准

- **AC-1**（REQ-1）有限 Decimal 的 `dumps` 输出等于 `str(d)`（`1.0`/`10.00`/`1.1`/
  `1234567890.1234567890`/`500`），两后端一致；既有 `test_decimal_encode`/`test_decimal_roundtrip`
  继续通过。
- **AC-2**（REQ-2/REQ-3）四个非有限 Decimal 在 `ignore_nan=True` 下输出 `null`（含键位）。
- **AC-3**（REQ-2/REQ-3）四个非有限 Decimal 在默认/`allow_nan=False` 下抛 `ValueError`（含键位）。
- **AC-4**（REQ-2/REQ-3）`allow_nan=True` 下 `NaN`→`NaN`、`sNaN`→`NaN`、`Infinity`→`Infinity`、
  `-Infinity`→`-Infinity`。
- **AC-5**（REQ-2/REQ-3）非有限 Decimal 键位：默认抛 `ValueError`；`ignore_nan=True` →
  `{"null": 1}`；`allow_nan=True` → `{"NaN": 1}`（sNaN 不可哈希，键位覆盖 NaN/Infinity/-Infinity）。
- **AC-6**（REQ-3）AC-1..AC-5、AC-8、AC-9 的输入×选项矩阵下，**分别验证**纯 Python 与 C 加速
  两种编码器：每个后端独立产出与期望字面量一致的输出与一致的异常类型/时机（不仅两两相等），
  再交叉确认两后端字节级一致；C 编码器对 Decimal 非有限值**原生**实现（不强制回退到纯 Python）
  且保持启用（接线检查通过）；最终 `python3 -m unittest discover -s simplejson/tests` 通过并保存
  命令、退出码与结果。
- **AC-7**（约束）diff 范围仅限允许文件；依赖不变；浮点策略、普通 float 编码与其余行为不变；
  无 AB/CD 产物；无强制回退机制。
- **AC-8**（REQ-2/REQ-3）非有限 Decimal 嵌套在容器任意深度（如 `[Decimal('NaN')]`、
  `{'x': Decimal('Infinity')}`、`[[Decimal('-Infinity')]]`、`{'a': [{'b': Decimal('sNaN')}]}`）
  时，三种策略与顶层值一致；两后端一致。
- **AC-9**（REQ-4/REQ-3）普通 float 编码无漂移：有限 float（`1.0`/`3.14`/`1e-6`/
  `1617161771.7650001`/`sys.float_info.min/max` 等）在两后端下输出与基线 `repr` 字节一致，不产生
  特殊 token；非有限 float 三态行为与 `test_float.py` 既有断言一致；`floatstr`/`encoder_encode_float`
  路径未被触碰；既有 `test_float.py`/`test_speedups.py` 保持通过。
- **AC-10**（REQ-5/REQ-1/REQ-2/REQ-3）新增回归用例由 `python3 -m unittest discover -s
  simplejson/tests` 实际发现并运行：Ran 计数包含新增用例、skipped 计数不因新增用例而增加（无
  `@unittest.skip`/`skipTest` 跳过旧用例、断言强度不低于基线），覆盖双后端、三种非有限策略与有限
  Decimal 精度/尾零格式；既有用例（`test_decimal_encode`/`test_decimal_roundtrip` 等）保持通过。
- **AC-11**（REQ-6）`CHANGES.txt` 与/或对应编码参数说明（`index.rst` 的
  `use_decimal`/`allow_nan`/`ignore_nan` 说明）准确描述 Decimal serialization 新行为并与实现
  一致：有限 Decimal 精度与尾零格式无变化（`Decimal('10.00')` → `10.00`，按 `str(value)` 精确
  编码、不得先转 `float`）；非有限 Decimal 在 `allow_nan=False` 拒绝、`ignore_nan=True` 输出
  `null`、`allow_nan=True` 输出规范 token（`sNaN`→`NaN`）；含边界与兼容示例；仅更新相关说明、
  不新增其他功能、不改依赖。

## 实现 TODO

- **TODO-1**（implement）纯 Python 编码器对 Decimal 非有限值套用浮点策略
  - 在 `_make_iterencode` 新增 `decimalstr` 闭包（参考 `floatstr`，用 `is_finite()/is_nan()/is_signed()`
    判断，`sNaN` 归入 `is_nan` → `NaN`）；四个 Decimal 分支改走该闭包；有限值仍 `str(value)`。
- **TODO-2**（implement）C 编码器对 Decimal 非有限值原生套用浮点策略（非强制回退）
  - 新增 `encoder_encode_decimal(s, obj)`：有限返回 `PyObject_Str(obj)`；非有限按
    `s->allow_or_ignore_nan` 处理（`JSON_IGNORE_NAN` → null、`JSON_ALLOW_NAN` → interned
    `JSON_NaN`/`JSON_Infinity`/`JSON_NegInfinity`，`sNaN` → `JSON_NaN`，否则 `ValueError`）；
    两处 Decimal 分支改走该函数；用 `PyObject_CallMethod` 调用 Decimal 谓词，不引入 libmpdec
    私有 API；C 路径原生实现，不得强制回退到纯 Python。
- **TODO-3**（implement）补充 Decimal 自动化回归（双后端、三种非有限策略、有限精度与尾零，可由
  unittest discover 发现运行）
  - 用例须可由 `python3 -m unittest discover -s simplejson/tests` 实际发现并运行；覆盖双后端（经
    `_for_each_encoder` 显式覆盖）、三种非有限策略（allow_nan=False 拒绝 / ignore_nan=True 输出
    null / allow_nan=True 输出规范 token，sNaN→NaN）、非有限键位、有限精度与尾零格式（`10.00`/
    `1.1`/`1234567890.1234567890`），并显式覆盖嵌套容器任意深度的值在三种策略下与顶层值一致；
    不跳过旧用例、不放宽断言。
- **TODO-4**（implement）更新相关说明与注释
  - 更新 `JSONEncoder` 构造函数 `use_decimal` docstring，说明非有限 Decimal 遵循
    `allow_nan`/`ignore_nan`（`sNaN` 归 `NaN`），并同步 C 端注释。
- **TODO-5**（implement）补充普通 float 无漂移回归用例（双后端分别验证）
  - 在 `test_decimal.py` 新增用例：有限 float（`1.0`/`3.14`/`1e-6`/`1617161771.7650001`/
    `sys.float_info.min/max` 等）在两后端下输出与基线 `repr` 字节一致（不出现特殊 token）；非有限
    float 三态行为不变；每个后端断言独立针对期望字面量；不改 `test_float.py`（超出 allowed_paths），
    该文件与 `test_speedups.py` 仅作回归保持通过。
- **TODO-6**（implement）更新用户可见说明（CHANGES.txt 与对应编码参数说明）
  - 在 `CHANGES.txt` 新增一条版本条目，说明 `simplejson.dumps` Decimal serialization 新行为：
    有限 Decimal 精度与尾零格式无变化；非有限 Decimal 遵循 `allow_nan`/`ignore_nan`（
    `allow_nan=False` 拒绝、`ignore_nan=True` 输出 `null`、`allow_nan=True` 输出规范 token，
    `sNaN`→`NaN`）。并在 `index.rst` 的 `dumps`/`JSONEncoder` `use_decimal`/`allow_nan`/
    `ignore_nan` 参数说明补充边界与兼容示例。仅更新相关说明、不新增其他功能、不改行为实现、不改依赖。

依赖关系：`TODO-3`、`TODO-4`、`TODO-5`、`TODO-6` 依赖 `TODO-1`、`TODO-2`（语义上，可同步编写）。

## 约束

- **允许**：`simplejson/encoder.py`（Decimal 分支 + docstring）、`simplejson/_speedups.c`
  （Decimal 分支 + 注释）、`simplejson/tests/test_decimal.py`、相关说明（docstring/注释）、
  `CHANGES.txt`（仅 Decimal serialization 相关说明条目）、`index.rst`（仅
  `use_decimal`/`allow_nan`/`ignore_nan` 编码参数相关说明）。
- **禁止**：改依赖；禁用/降级 C 编码器；以强制回退绕过 C 编码器；改浮点策略或使普通 float
  编码产生漂移（有限 float `repr` 与非有限 float 三态策略均不得变）；改无关行为；跳过既有用例
  （`@unittest.skip`/`skipTest` 等）或放宽既有断言；使用真实外部服务；生成 AB/CD TODO 或产物。
- **保持**：有限 Decimal 精度与尾零格式，且不得为统一非有限值处理先把有限 Decimal 转成 `float`；
  普通 float 编码字节级输出不变；`ignore_nan` 覆盖 `allow_nan` 的优先级；`use_decimal=False` 时
  Decimal 走 `default` 抛 `TypeError`；C 扩展可用性（`c_make_encoder` 接线）；既有测试全部通过。
- **明确排除**：AB、CD（用户已明确排除）；模拟编译/部署/功能测试（仅本地 review + UT）。

## 构建与验证

- 本地测试前：`python3 setup.py build_ext --inplace`（构建目录与 `.so` 不提交）。
- 最终验证：本地 review 变更后执行 `python3 -m unittest discover -s simplejson/tests`，
  保存命令、退出码与结果；仅本地 review 与 UT，不执行模拟编译/部署/功能测试/AB/CD，不使用真实
  外部服务。

## 非目标说明

- 有限 Decimal 指数形式的 `str()` 大写 `E`（如 `Decimal('1E+3')` → `'1E+3'`）为既有基线，
  与本次非有限值策略无关，保持现状。
- `sNaN` 不可哈希，键位用例仅覆盖 `NaN`/`Infinity`/`-Infinity`；`sNaN` 在值位置与嵌套值位置覆盖。
- 本阶段仅产出/更新需求与计划产物，不进行代码实现、构建、测试、部署、功能测试、AB/CD。
