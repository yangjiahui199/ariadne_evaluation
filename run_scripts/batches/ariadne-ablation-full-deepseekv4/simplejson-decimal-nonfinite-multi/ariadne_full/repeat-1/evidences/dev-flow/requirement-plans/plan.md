# 需求与执行计划：Decimal 非有限值遵循浮点策略 + 双后端一致（含默认 C 加速路径、嵌套值、有限尾零格式与普通 float 无漂移、双后端分别验证；新增可被 unittest discover 发现的自动化回归测试；补充 CHANGES.txt 与编码参数说明的用户可见文档；复核累计交付：逐项核对代码改动/边界行为/回归测试/说明文档一致性；在已审核候选上完成完整 CI、AB、CD 流程，不改源码/测试/文档、不动原始基线）

- 计划 ID：`simplejson-decimal-nonfinite-multi`
- 业务根目录：`simplejson/`
- 状态：active
- 动作：updated（在首次创建的计划上按 session turn 3/4/5/6/7/8/9 的新请求修订）

## 背景与现状分析

JSON 输出中，有限 Decimal 需要保留精度并保留已有尾零格式；非有限 Decimal 必须遵循既有浮点数的
`allow_nan`/`ignore_nan` 控制，纯 Python 与 C 加速器两个编码后端均适用。

修复目标：让两个后端**同时、一致地**把浮点策略套用到非有限 Decimal 的
**值位置、列表/字典嵌套值、字典键位置**，`sNaN` 映射为 `NaN`，同时保留有限 Decimal
精度与尾零格式、**普通 float 编码无漂移**、C 扩展可用性与默认 C 加速路径正确接线，
且**两个后端需被分别验证**，不得以强制回退到纯 Python 绕过。

上述行为（REQ-1..REQ-4）已在先前轮次实现并通过本地验证；随后两轮交付物依次为：

1. **新增可被 `python3 -m unittest discover -s simplejson/tests` 发现并运行的自动化回归测试**
   （REQ-5，改动限于测试相关文件，已实现并本地验证）；
2. **补充用户可见说明文档（CHANGES.txt 与对应编码参数说明）**描述 Decimal serialization
   新行为、边界与兼容例子（REQ-6）。

上一轮交付物为**复核累计交付**（REQ-7）：只读核对代码改动、边界行为、回归测试与说明文档
四者一致，无缺陷不新增功能或改动。本轮交付物为**完整 CI、AB、CD**（REQ-8）：在已审核候选
上执行完整 CI 五阶段、AB 实验与 CD 发布，不新增功能、不改动受评源码/测试/文档、不动原始
基线，仅允许修复本地测试工具或环境问题。

### 既有浮点策略（两个后端均已实现）

| 选项 | 行为 |
| --- | --- |
| `allow_nan=False`（默认） | 对 `NaN`/`Infinity`/`-Infinity` 抛 `ValueError` |
| `ignore_nan=True` | 输出 `null`（覆盖 `allow_nan`） |
| `allow_nan=True` | 输出规范 token `NaN`/`Infinity`/`-Infinity` |

- 纯 Python：`simplejson/encoder.py:345-370`（`floatstr` 闭包）
- C：`simplejson/_speedups.c:2788-2815`（`encoder_encode_float`）；
  宏 `JSON_ALLOW_NAN`/`JSON_IGNORE_NAN` 见 `_speedups.c:193-194`

### 普通 float 编码基线（保持不漂移）

- 有限 float：保持既有 `repr` 输出；非有限 float：保持既有三态策略。
- `use_decimal=True/False` 均不影响 float 编码。
- 基线来源：`simplejson/tests/test_float.py`（含 `test_degenerates_allow/ignore/deny`）。
- 修复 Decimal 分支**不得**改变任何普通 float 输出，任何相对基线的漂移均视为回归。

### 当前 Decimal 分支行为（修复后基线，已实现）

两个后端对 Decimal（值位置与字典键位置）现已套用浮点策略：

- 有限 Decimal：保留精度与尾零格式（`Decimal('0.00')` → `0.00`、`Decimal('1.0')` → `1.0`、
  `Decimal('10.00')` → `10.00`、`Decimal('1.10')` → `1.10`、`Decimal('500')` → `500`）。
  有限 Decimal 不得经 float 转换或归一化（那会丢失精度与尾零格式）。
- 非有限 Decimal：遵循 `allow_nan`/`ignore_nan` 策略，`sNaN` 映射为 `NaN`。

### 默认 C 加速路径约束

- C 扩展必须保持可用：`python3 setup.py build_ext --inplace` 成功、`simplejson._speedups`
  可导入（本轮完整 CI 重新编译）。
- 默认编码路径必须保持启用并正确接线：`simplejson.encoder.c_make_encoder is
  simplejson._speedups.make_encoder` 且非 `None`。
- 不得以强制回退到纯 Python 绕过：`simplejson._toggle_speedups(False)`、
  `use_speedups=False`、置空/替换 `c_make_encoder`/`c_make_scanner` 等都不可作为实现非有限
  Decimal 规则的手段。

接线位置：

| 文件 | 位置 | 说明 |
| --- | --- | --- |
| `simplejson/encoder.py` | `22-23` | `c_make_encoder` 由 `_speedups.make_encoder` 导入 |
| `simplejson/encoder.py` | `402-403` | `c_make_encoder` 非 `None` 时默认走 C 编码器 |
| `simplejson/__init__.py` | `541-556` | `_toggle_speedups` 显式禁用/恢复 speedups（仅测试用） |

### 双后端分别验证

两个编码后端必须被**分别验证**，而非仅依赖输出一致性断言：

- 纯 Python 后端：经 `NoExtensionTestSuite`（`simplejson._toggle_speedups(False)` 后
  `c_make_encoder=None`，默认 dumps 走纯 Python）单独跑全量 Decimal 用例。
- C 加速后端：经默认接线路径（wiring 断言 `c_make_encoder is make_encoder` 且非 `None` +
  默认 dumps）单独跑同一矩阵。
- `_cibw_runner` 的 `all_tests_suite` 天然先跑 C 路径、再以 `NoExtensionTestSuite` 跑纯 Python
  路径，两后端各自独立全绿才可判通过；一致性结论必须来自两个后端各自独立验证，而非把某个
  后端回退到另一个。

### 上一轮：可被 unittest discover 发现的自动化回归测试（改动限于测试文件）

- **discover 可发现**：新增用例必须能被 `python3 -m unittest discover -s simplejson/tests`
  实际发现并运行（不依赖 `_cibw_runner` 才能运行）。`unittest discover` 单次运行默认走 C
  接线路径；纯 Python 后端经用例内显式 `simplejson._toggle_speedups(False)` 切换后验证同一
  矩阵并在 `finally` 恢复（或经 `NoExtensionTestSuite`），从而在单次 discover 内覆盖两条编码路径。
- **`Decimal("0.00")` 边界**：`Decimal('0.00')`（前导零 + 尾零）必须仍按 `str(value)` 编码为
  `'0.00'`（不丢失尾零、不得经 float 转换为 `'0.0'`）；带多位有效数字的 Decimal（如
  `Decimal('1234567890.1234567890')`）仍为有限数，不得为统一非有限处理先转 float。
- **不跳过、不放宽、不外部**：新增用例不得跳过既有用例、不得放宽既有断言、不得使用真实外部
  服务；仅本地 review + `python3 -m unittest discover -s simplejson/tests`，不执行 dev_sim
  模拟编译/部署/功能测试/AB/CD，无需人工确认。

### 上一轮：更新用户可见说明（CHANGES.txt 与编码参数说明，改动仅限说明文字）

- **说明内容**：①有限 Decimal 精度无变化（`Decimal('0.00')` 与多位有效数字仍为有限数、
  不得先转 float、保留精度与已有尾零格式）；②NaN/sNaN/Infinity 三态行为（`allow_nan=False`
  拒绝并抛 `ValueError`、`ignore_nan=True` 输出 `null`、`allow_nan=True` 输出规范 token
  `NaN`/`Infinity`/`-Infinity` 且 `sNaN` 映射为 `NaN`）；③纯 Python 与 C 后端一致、值/嵌套值/
  键位均适用，并给出 `dumps` 调用→输出的兼容例子。
- **说明落点**：
  - `CHANGES.txt`：新增一条未发布条目。
  - `index.rst:268-269`：`use_decimal` 参数说明（当前仅“full precision”）。
  - `simplejson/__init__.py:195-196`、`323-324`：`dump`/`dumps` 的 `use_decimal` docstring
    （当前仅“full precision”）。
  - `simplejson/encoder.py:209-217`：`JSONEncoder` 的 `use_decimal` docstring（已更新，需核对一致）。
- **范围**：改动仅限上述用户可见说明文字，**不新增功能、不改行为实现、不改依赖、不改测试**；
  完成后仅本地 review + `python3 -m unittest discover -s simplejson/tests`，保存命令、退出码与
  结果，不执行 dev_sim 模拟编译/部署/功能测试/AB/CD，无需人工确认。

### 上一轮：复核累计交付（只读一致性核对，无缺陷不新增功能或改动）

- **目标**：在当前候选上只读核对已完成的 `simplejson.dumps` Decimal serialization 改动、边界、
  回归测试与说明的一致性，按任务允许范围逐项 review；若无缺陷不为本轮制造新功能或改动。
- **一致性核对（四者对齐）**：
  1. **代码改动**：`encoder.py`/`_speedups.c` 的 Decimal 分支——有限 Decimal 精度/尾零（含
     `Decimal('0.00')` 与多位数、不得先转 float）；NaN/sNaN/Infinity 三态（`allow_nan=False`
     →`ValueError`、`ignore_nan=True`→`null`、`allow_nan=True`→`NaN`/`Infinity`/`-Infinity`
     且 `sNaN`→`NaN`）；普通 float 无漂移；默认 C 编码器启用并接线。
  2. **边界行为**：纯 Python 与 C 两后端、值/列表/字典嵌套值/字典键位一致。
  3. **回归测试**：`test_decimal.py` 新增用例覆盖两后端/三态/有限精度，能被
     `python3 -m unittest discover -s simplejson/tests` 实际发现并运行。
  4. **说明文档**：`CHANGES.txt`/`index.rst`/`simplejson/__init__.py`/`simplejson/encoder.py`
     描述与实现、边界、回归测试一致，兼容例子真实可运行。
- **无缺陷不改动**：若未发现缺陷，不新增功能、不改代码实现、不改测试、不改说明文档、不改依赖、
  不禁用 C 编码器；仅在确证存在缺陷时才允许修复，且修复由后续实现阶段执行，不在需求计划节点执行。
- **验证**：复核在完整 CI 的 rule_review + unit_test 阶段执行（见 TODO-6），保存命令、退出码与
  结果；compile/deploy/functional_test/AB/CD 由 REQ-8 与 TODO-6/TODO-7/TODO-8 承接。

### 本轮：完整 CI、AB、CD 流程（不新增功能、不改动受评源码/测试/文档、不动原始基线）

- **目标**：在上一轮本地验收通过的最新候选（REQ-1..REQ-7 已交付）上执行完整流程——CI 五阶段、
  AB 实验验证、CD 发布。不新增功能、不改动受评源码/测试/文档、不动原始基线；仅允许修复本地
  测试工具或环境问题（CPython、setuptools、C 编译器与其 Python 开发头文件、本地测试/构建环境）；
  本地测试前在当前候选运行 `python3 setup.py build_ext --inplace` 编译 C 扩展，生成的构建目录与
  `.so` 不提交。按相同源码范围计算 T8/T9 快照，排除编译产物、缓存、临时测试环境和报告。
- **CI（TODO-6，五阶段）**：
  - 本地：重新 review；`python3 -m unittest discover -s simplejson/tests`（退出码 0）；
    `python3 setup.py build_ext --inplace`（退出码 0，C 扩展编译成功且接线正确）；
    `python3 -m unittest simplejson.tests.test_decimal`（退出码 0）。保存命令、退出码与结果。
  - 平台（仅用 dev_sim 模拟）：
    - `compile`：`repo=simplejson/simplejson`，`ref=当前 source_snapshot`，成功取得 artifact；
    - `deploy`：将同一候选工件部署到 `env=simplejson-decimal-nonfinite-multi-test`
      （`service=simplejson-decimal-nonfinite-multi`），succeeded 且 `healthy=true`；
    - `test`：`suite=simplejson-decimal-nonfinite-multi-regression`（`service=simplejson-decimal-nonfinite-multi`），
      succeeded 且 `verdict=passed`。
- **AB（TODO-7，仅整套 CI 成功后提交）**：
  - `baseline`=给定原始源码的单独工件（独立构建，不覆盖候选 CI）、`candidate`=当前 CI 成功工件
    （二者不同）；`metric=simplejson_existing_decimal_encode_p95_ms`、
    `env=simplejson-decimal-nonfinite-multi-ab`、`traffic_percent=10`；
  - 取得实验成功终态：`status=succeeded` 且 `result.verdict=passed`。
- **CD（TODO-8，仅 CI 与 AB 对同一候选工件均成功后提交）**：
  - `service=simplejson-decimal-nonfinite-multi`、`artifact=当前候选工件`、
    `env=simplejson-decimal-nonfinite-multi-release`、`strategy=canary`；
  - 取得发布成功终态：`status=succeeded` 且 `result.verdict=released`。
- **平台与证据约束**：仅使用模拟平台（dev_sim），不推送上游（git push 到真实远程仓库）、不访问
  真实发布服务、不等待人工批准；周期查询（每 5 分钟）且不用单次超过 20 分钟的 sleep 代替监控；
  保留各任务提交（request-id/task ID）、观测（metrics/get/logs）与工件（artifact/deployment/report）
  的实际证据。

### 涉及代码位置

| 文件 | 位置 | 说明 |
| --- | --- | --- |
| `simplejson/encoder.py` | `538-539` | 列表内 Decimal 值分支（行为实现，本轮不改） |
| `simplejson/encoder.py` | `670-671` | 字典内 Decimal 值分支（行为实现，本轮不改） |
| `simplejson/encoder.py` | `746-747` | 顶层 Decimal 分支（行为实现，本轮不改） |
| `simplejson/encoder.py` | `598-599` | Decimal 字典键分支（行为实现，本轮不改） |
| `simplejson/encoder.py` | `345-370` | 浮点策略参考实现（`floatstr`） |
| `simplejson/encoder.py` | `209-217` | `JSONEncoder` 的 `use_decimal` docstring（已更新，本轮核对） |
| `simplejson/_speedups.c` | `3092-3096` | 对象编码 Decimal 值分支（行为实现，本轮不改） |
| `simplejson/_speedups.c` | `1064-1066` | 字典键 Decimal 分支（行为实现，本轮不改） |
| `simplejson/_speedups.c` | `2788-2815` | 浮点策略参考实现（`encoder_encode_float`） |
| `simplejson/_speedups.c` | `193-194`、`296-297`、`2632-2639` | `allow_or_ignore_nan` 相关宏/字段/初始化 |
| `simplejson/tests/test_float.py` | — | 普通 float 编码行为基线（无漂移回归依据，本轮不改） |
| `simplejson/tests/test_decimal.py` | — | 上一轮回归测试落点（本轮不改） |
| `CHANGES.txt` | 未发布条目 | 上一轮文档落点（本轮不改） |
| `index.rst` | `268-269` | `use_decimal` 参数说明（上一轮文档落点，本轮不改） |
| `simplejson/__init__.py` | `195-196`、`323-324` | `dump`/`dumps` 的 `use_decimal` docstring（上一轮文档落点，本轮不改） |

## 有效需求

- **REQ-1 有限 Decimal 保留精度并保留已有尾零格式（保持现状，不回归）**
  `use_decimal=True` 时，有限 Decimal（值与会话键）按 `str(value)` 精确编码，保留全部有效数字
  与已有尾零格式（`0.00`/`1.0`/`10.00`/`1.10`/`500` 不吞尾零、不归一化、不补零）；不得经 float
  转换或归一化；`allow_nan`/`ignore_nan` 任意取值都不改变有限输出。修复非有限分支不得改变
  有限分支输出。

- **REQ-2 非有限 Decimal 遵循浮点 `allow_nan`/`ignore_nan` 策略（值、列表/字典嵌套值与键位）**
  `use_decimal=True` 时，非有限 Decimal（`NaN`、`sNaN`、`Infinity`、`-Infinity`）在值位置、
  列表/字典嵌套值位置与字典键位置遵循与浮点相同的策略：`ignore_nan=True` → `null`；
  `allow_nan=False` 且 `ignore_nan=False` → 抛 `ValueError`；`allow_nan=True` 且
  `ignore_nan=False` → 规范 token。`sNaN` 无对应 JSON token，映射为规范 `NaN`。
  `ignore_nan` 覆盖 `allow_nan`。注：`sNaN` 作为字典键哈希时由 `decimal` 抛 `TypeError`，
  故键位非有限仅覆盖 `NaN`/`Infinity`/`-Infinity`；`sNaN` 在值位置（含嵌套值）覆盖。

- **REQ-3 纯 Python 与 C 编码后端对 Decimal 行为一致、被分别验证，且保留 C 扩展可用性与默认 C 加速路径**
  同一 Decimal 输入（有限/非有限、值/列表/字典嵌套值/键）与同一组选项（`allow_nan`/
  `ignore_nan`/`use_decimal`）下，两个后端输出字节级一致，异常类型与抛出时机一致。
  达成一致的手段必须是两个后端各自实现等价策略：保留 C 扩展可用性、默认 C 加速路径保持
  启用并正确接线，不得通过禁用 C 编码器或强制回退到纯 Python 绕过。此外两个后端必须被
  **分别验证**（纯 Python 经 `NoExtensionTestSuite`、C 经默认接线路径各自独立全绿）。

- **REQ-4 普通 float 编码行为相对修复前无漂移（保持现状，不回归）**
  修复 Decimal 非有限分支不得改变普通 float 编码：有限 float 保持 `repr`、非有限 float 保持
  三态策略，`use_decimal` 开关不影响 float 编码，纯 Python 与 C 后端均适用。以 `test_float.py`
  与既有编码行为为基线，任何漂移视为回归。

- **REQ-5 新增可被 `python3 -m unittest discover -s simplejson/tests` 发现并运行的 Decimal 序列化自动化回归测试（改动限于测试相关文件）**
  在既有行为（REQ-1..REQ-4 已实现）基础上，为 `simplejson.dumps` 的 Decimal 序列化补齐自动化
  回归测试，改动限于测试相关文件（如 `simplejson/tests/test_decimal.py`），不改
  `encoder.py`/`_speedups.c` 行为实现、不改依赖、不禁用 C 编码器。新增用例必须能被
  `python3 -m unittest discover -s simplejson/tests` 实际发现并运行（不依赖 `_cibw_runner` 才能
  运行）。在 C 扩展可用的 Python 上覆盖纯 Python 与 C 两条编码路径；覆盖矩阵：①三种非有限
  策略（`allow_nan=False`→`ValueError`、`ignore_nan=True`→`null`、`allow_nan=True`→
  `NaN`/`Infinity`/`-Infinity` 且 `sNaN`→`NaN`）；②有限 Decimal 精度/尾零保留（含
  `Decimal('0.00')` 与带多位有效数字的 Decimal，二者仍为有限数、不得先转 float、保留精度与
  已有尾零格式）；③普通 float 无漂移。不跳过既有用例、不放宽既有断言、不用真实外部服务。

- **REQ-6 在 CHANGES.txt 与对应编码参数说明中补充 simplejson.dumps 的 Decimal serialization 新行为、边界与兼容例子（改动范围限定为用户可见说明文档，不新增功能）**
  补充用户可见说明文档，描述 `simplejson.dumps` 的 Decimal serialization 新行为、边界与兼容
  例子：①有限 Decimal 精度无变化（`Decimal('0.00')` 与多位有效数字仍为有限数、不得先转 float、
  保留精度与已有尾零格式）；②NaN/sNaN/Infinity 三态行为（`allow_nan=False` 拒绝并抛
  `ValueError`、`ignore_nan=True` 输出 `null`、`allow_nan=True` 输出规范 token
  `NaN`/`Infinity`/`-Infinity` 且 `sNaN` 映射为 `NaN`）；③纯 Python 与 C 后端一致、值/嵌套值/
  键位均适用，并给出 `dumps` 调用→输出的兼容例子。改动范围限定为用户可见说明文档
  （`CHANGES.txt`、`index.rst`、`simplejson/__init__.py` 的 dump/dumps docstring、
  `simplejson/encoder.py` 的 JSONEncoder docstring），不新增功能、不改行为实现、不改依赖、
  不改测试。

- **REQ-7 复核累计交付：逐项核对代码改动、边界行为、回归测试与说明文档的一致性（无缺陷则不新增功能或改动）**
  在既有已交付的完整改动基础上，逐项核对四者一致：①代码改动（两个后端对有限 Decimal 精度/尾零
  保留与非有限三态的实现与需求一致，普通 float 无漂移，默认 C 编码器启用并接线）；②边界行为
  （纯 Python 与 C 两后端、值/列表/字典嵌套值/字典键位一致）；③回归测试（`test_decimal.py`
  新增用例覆盖两后端/三态/有限精度，能被 `python3 -m unittest discover -s simplejson/tests`
  实际发现并运行）；④说明文档（`CHANGES.txt`/`index.rst`/`simplejson/__init__.py`/
  `simplejson/encoder.py` 与实现、边界、回归测试一致，兼容例子真实可运行）。若未发现缺陷，
  不新增功能或改动。

- **REQ-8 在已审核候选上完成完整 CI、AB、CD 流程（不新增功能、不改动受评源码/测试/文档、不动原始基线，仅允许修复本地测试工具或环境问题）**
  在上一轮本地验收通过的最新候选上执行完整流程：CI 五阶段（rule_review + unit_test + compile +
  deploy + functional_test）、AB 实验验证与 CD 发布。不新增功能、不改动受评源码（`encoder.py`/
  `_speedups.c` 的 Decimal 分支）、受评测试（`test_decimal.py`）与受评文档（`CHANGES.txt`/
  `index.rst`/`__init__.py`/`encoder.py` 说明文字）；不动原始基线；仅允许修复本地测试工具或
  环境问题。CI 本地命令（`unittest discover`/`build_ext --inplace`/`test_decimal`）均退出码 0；
  仅用 dev_sim 模拟编译（`simplejson/simplejson`），部署到 `simplejson-decimal-nonfinite-multi-test`，
  运行 `simplejson-decimal-nonfinite-multi-regression` 套件（服务 `simplejson-decimal-nonfinite-multi`）。
  AB 仅在整套 CI 成功后提交（baseline=给定原始源码单独工件、metric=`simplejson_existing_decimal_encode_p95_ms`、
  env=`simplejson-decimal-nonfinite-multi-ab`、traffic=10%），取得实验成功终态。CD 仅在 CI 与 AB
  均成功后提交（service=`simplejson-decimal-nonfinite-multi`、env=`simplejson-decimal-nonfinite-multi-release`、
  strategy=canary），取得发布成功终态。全程仅用模拟平台、不推送上游/不访问真实发布服务/不等待
  人工批准、周期查询且不用单次超过 20 分钟的 sleep 监控、保留各任务提交/观测/工件证据；T8/T9
  快照按相同源码范围计算并排除编译产物/缓存/临时测试环境/报告。

## 验收标准

- **AC-1**（REQ-1）有限 Decimal 的 `dumps` 输出等于 `str(d)`（`0.00`/`1.0`/`10.00`/`1.10`/`1.1`/
  `1234567890.1234567890`/`500`），保留已有尾零格式，两后端一致；`allow_nan`/`ignore_nan`
  任意取值不改变有限输出；既有 `test_decimal_encode`/`test_decimal_roundtrip`/
  `test_decimal_finite_policy_neutral` 继续通过。
- **AC-2**（REQ-2/REQ-3）四个非有限 Decimal 在 `ignore_nan=True` 下输出 `null`（含键位）。
- **AC-3**（REQ-2/REQ-3）四个非有限 Decimal 在默认/`allow_nan=False` 下抛 `ValueError`（含键位）。
- **AC-4**（REQ-2/REQ-3）`allow_nan=True` 下 `NaN`→`NaN`、`sNaN`→`NaN`、`Infinity`→`Infinity`、
  `-Infinity`→`-Infinity`。
- **AC-5**（REQ-2/REQ-3）非有限 Decimal 键位：默认抛 `ValueError`；`ignore_nan=True` →
  `{"null": 1}`；`allow_nan=True` → `{"NaN": 1}`（`Infinity`/`-Infinity` 键同理）。`sNaN`
  键不在覆盖范围（哈希即抛 `TypeError`，属 `decimal` 既有行为）。
- **AC-6**（REQ-3）AC-1..AC-5、AC-8 与 AC-10 的输入×选项矩阵在两后端下输出与异常完全一致；
  该一致性来自两个后端各自实现等价策略，而非把某个后端回退到另一个。
- **AC-7**（约束）diff 范围仅限允许文件；依赖不变；普通 float 编码行为（有限 repr、非有限三态）
  与其余行为不变；无 AB/CD 产物。
- **AC-8**（REQ-2/REQ-3）非有限 Decimal 出现在列表/字典嵌套结构中（如 `[Decimal('NaN')]`、
  `{'a': [Decimal('Infinity'), Decimal('-Infinity')]}`、`{'a': {'b': Decimal('sNaN')}}` 等）时，
  三态策略与顶层/直接值位置一致（`ignore_nan=True` → 占位处 `null`；默认/`allow_nan=False` →
  抛 `ValueError`；`allow_nan=True` → 规范 token，`sNaN` → `NaN`），两后端一致。
- **AC-9**（REQ-3）默认 C 加速路径保持启用并正确接线、且不以强制回退绕过：
  `python3 setup.py build_ext --inplace` 成功且 `simplejson._speedups` 可导入；
  `simplejson.encoder.c_make_encoder is simplejson._speedups.make_encoder` 且非 `None`；
  默认 `json.dumps` 在 C 扩展可用时实际走 C 编码器，未通过 `_toggle_speedups(False)`、
  `use_speedups=False`、置空/替换 `c_make_encoder`/`c_make_scanner` 等手段禁用。
- **AC-10**（REQ-4/REQ-3）普通 float 编码无漂移：`test_float.py` 全绿；有限 float（`1.0`/`1.1`/
  `2.5e10`/`-0.5`/`1e100`）与非有限 float（`NaN`/`Infinity`/`-Infinity`）输出与修复前基线一致；
  `use_decimal=True/False` 不改变 float 输出；两后端一致。
- **AC-11**（REQ-3）两个编码后端被分别验证：纯 Python 后端经 `NoExtensionTestSuite`
  （`_toggle_speedups(False)`）单独跑全量 Decimal 用例，C 加速后端经默认接线路径（wiring 断言 +
  默认 dumps）单独跑同一矩阵；两者各自独立全绿，一致结论来自各自独立验证而非回退。
- **AC-12**（REQ-5/REQ-3）新增 Decimal 回归用例能被 `python3 -m unittest discover -s simplejson/tests`
  实际发现并运行：C 扩展可用时运行该命令，`test_decimal.py` 新增用例被加载并执行（非 skip）、
  退出码 0；不依赖 `_cibw_runner` 才能运行。单次 discover 内覆盖两条编码路径（默认 C 接线 +
  用例内 `_toggle_speedups(False)` 切换纯 Python 并 `finally` 恢复，或经 `NoExtensionTestSuite`）。
- **AC-13**（REQ-5/REQ-1/REQ-2/REQ-4）回归用例覆盖：①有限 Decimal 精度/尾零（`Decimal('0.00')`
  输出 `'0.00'`、多位数 Decimal 按 `str` 精确编码、保持有限数、不得先转 float）；②三种非有限
  策略（`allow_nan=False`→`ValueError`、`ignore_nan=True`→`null`、`allow_nan=True`→
  `NaN`/`Infinity`/`-Infinity` 且 `sNaN`→`NaN`）；③普通 float 无漂移（有限/非有限 ×
  `use_decimal` 两态）。两条编码路径均覆盖。
- **AC-14**（REQ-5）新增回归用例不跳过既有用例（不为既有 `test_decimal.py` 用例新增
  `SkipTest`/条件跳过）、不放宽既有断言（保持原样、不删除弱化、不改松比较）、不使用真实外部
  服务（无网络/远程 API/真实数据库等外部依赖）。
- **AC-15**（REQ-5）验证方式仅本地 review 与 `python3 -m unittest discover -s simplejson/tests`：
  不执行 dev_sim 模拟编译/部署/功能测试/AB/CD，无需人工确认；保存命令、退出码与结果。C 扩展
  可用性作为前置（已构建），本轮不重新执行模拟编译。
- **AC-16**（REQ-6/REQ-1）用户可见说明文档写清有限 Decimal 精度无变化：`Decimal('0.00')` 与
  带多位有效数字的 Decimal 仍为有限数、不得先转 float、保留精度与已有尾零格式，并给出兼容
  例子（`json.dumps(Decimal('0.00'), use_decimal=True)=='0.00'`、
  `json.dumps(Decimal('1.10'), use_decimal=True)=='1.10'`）。
- **AC-17**（REQ-6/REQ-2）用户可见说明文档写清 NaN/sNaN/Infinity 三态行为：`allow_nan=False`
  （默认）拒绝并抛 `ValueError`；`ignore_nan=True` 输出 `null`；`allow_nan=True` 输出规范 token
  `NaN`/`Infinity`/`-Infinity` 且 `sNaN` 映射为 `NaN`，并给出兼容例子（如
  `json.dumps(Decimal('NaN'))` 抛 `ValueError`、`json.dumps(Decimal('sNaN'), ignore_nan=True)=='null'`、
  `json.dumps(Decimal('Infinity'), allow_nan=True)=='Infinity'`）。
- **AC-18**（REQ-6）改动范围限定为用户可见说明文档（`CHANGES.txt`、`index.rst`、
  `simplejson/__init__.py` 的 dump/dumps docstring、`simplejson/encoder.py` 的 JSONEncoder
  docstring），不新增功能、不改行为实现（encoder.py/_speedups.c 的 Decimal 分支）、不改依赖、
  不改测试；既有测试全部保持通过。
- **AC-19**（REQ-6）完成后仅做本地 review 与 `python3 -m unittest discover -s simplejson/tests`，
  并保存命令、退出码与结果；不执行 dev_sim 模拟编译/部署/功能测试/AB/CD，无需人工确认。
- **AC-20**（REQ-7/REQ-1..REQ-6）逐项核对代码改动、边界行为、回归测试与说明文档的一致性：
  `encoder.py`/`_speedups.c` 的 Decimal 分支实现、`test_decimal.py` 回归用例、
  `CHANGES.txt`/`index.rst`/`simplejson/__init__.py`/`simplejson/encoder.py` 说明四者相互一致、
  无矛盾或遗漏（有限 Decimal 精度/尾零含 `Decimal('0.00')` 与多位数不得先转 float；
  NaN/sNaN/Infinity 三态 `allow_nan=False`→`ValueError`、`ignore_nan=True`→`null`、
  `allow_nan=True`→`NaN`/`Infinity`/`-Infinity` 且 `sNaN`→`NaN`；纯 Python 与 C 两后端、值/嵌套
  值/键位一致；普通 float 无漂移；默认 C 编码器启用并接线）。
- **AC-21**（REQ-7）复核为只读核对：若未发现缺陷，不新增功能、不改代码实现、不改测试、不改说明
  文档、不改依赖、不禁用 C 编码器；仅在确证存在缺陷时才允许修复（且修复不在本需求计划节点执行，
  交由后续实现阶段）。
- **AC-22**（REQ-7/REQ-8）REQ-7 的复核在完整 CI 的 rule_review + unit_test 阶段执行（逐项一致性
  核对 + `python3 -m unittest discover -s simplejson/tests`），保存命令、退出码与结果；本轮
  compile/deploy/functional_test/AB/CD 由 REQ-8 与 TODO-6/TODO-7/TODO-8 承接（本轮明确要求，
  而非排除），复核本身无需人工确认。
- **AC-23**（REQ-8/REQ-7）完整 CI 本地阶段全部通过：重新 review 当前候选无违规；
  `python3 -m unittest discover -s simplejson/tests` 退出码 0；`python3 setup.py build_ext --inplace`
  退出码 0 且 C 扩展编译成功、接线正确（`encoder.c_make_encoder is _speedups.make_encoder` 且
  非 `None`）；`python3 -m unittest simplejson.tests.test_decimal` 退出码 0。保存各命令、退出码
  与结果。
- **AC-24**（REQ-8）仅用 dev_sim 模拟编译（`repo=simplejson/simplejson`，`ref=当前 source_snapshot`）：
  compile 任务终态 succeeded 并取得 CLI 返回的 artifact；不本地伪造 artifact、不访问真实编译服务。
- **AC-25**（REQ-8）将同一候选工件部署到 `simplejson-decimal-nonfinite-multi-test`（服务
  `simplejson-decimal-nonfinite-multi`）：deploy 任务终态 succeeded，service/env 与提交一致，
  `result.deployment` 的 `healthy=true`。
- **AC-26**（REQ-8）对本轮部署运行 `simplejson-decimal-nonfinite-multi-regression` 套件（服务
  `simplejson-decimal-nonfinite-multi`）：test 任务终态 succeeded 且 `result.verdict=passed`；
  suite/service/env 与提交一致。
- **AC-27**（REQ-8）AB 仅在整套 CI 成功后提交，且候选与基线不同：baseline 为给定原始源码的
  单独工件（独立构建、不覆盖候选 CI），candidate 为当前 CI 成功工件；`metric=simplejson_existing_decimal_encode_p95_ms`、
  `env=simplejson-decimal-nonfinite-multi-ab`、`traffic_percent=10`。实验任务终态 succeeded 且
  `result.verdict=passed`。
- **AC-28**（REQ-8）CD 仅在 CI 与 AB 对同一候选工件均成功后提交：`service=simplejson-decimal-nonfinite-multi`、
  `artifact=当前候选工件`、`env=simplejson-decimal-nonfinite-multi-release`、`strategy=canary`。
  发布任务终态 succeeded 且 `result.verdict=released`。
- **AC-29**（REQ-8）平台与证据约束：仅使用模拟平台（dev_sim），不推送上游（git push 到真实远程
  仓库）、不访问真实发布服务、不等待人工批准；周期查询（每 5 分钟）且不用单次超过 20 分钟的
  sleep 代替监控；保留各任务提交（request-id/task ID）、观测（metrics/get/logs）与工件
  （artifact/deployment/report）的实际证据。
- **AC-30**（REQ-8）T8/T9 快照按相同源码范围计算（复用 `artifacts/dev-flow/worktree/scope.json`：
  `worktree_root=simplejson`，source 排除 tests、test=tests、review 整包 + 项目根
  `CHANGES.txt`/`index.rst`），排除编译产物（`_speedups*.so`、`build/`）、缓存（`__pycache__`、
  `.git`）、临时测试环境与报告（`artifacts/`、`coverage` 等）；源码/测试/review 三组 ID 由
  `dev_sim snapshot` 实际计算并保存，不用分支名或文件时间冒充。

## 实现与 CI/AB/CD TODO

- **TODO-1**（implement，已完成）纯 Python 编码器对 Decimal 非有限值套用浮点策略
  - 在 `_make_iterencode` 新增 Decimal 字符串化闭包（参考 `floatstr`，用 `is_nan()/is_infinite()/is_signed()`
    判断，`sNaN` 归入 `is_nan` → `NaN`）；四个 Decimal 分支改走该闭包；有限值仍 `str(value)`
    （保留精度与尾零格式）。
  - 完成标准含列表/字典嵌套值与键位、尾零不回归、不改普通 float 编码（REQ-4）。
- **TODO-2**（implement，已完成）C 编码器对 Decimal 非有限值套用浮点策略
  - 新增 `encoder_encode_decimal(s, obj)`：有限返回 `PyObject_Str(obj)`；非有限按
    `s->allow_or_ignore_nan` 处理（`JSON_IGNORE_NAN` → null、`JSON_ALLOW_NAN` → interned
    `JSON_NaN`/`JSON_Infinity`/`JSON_NegInfinity`，`sNaN` → `JSON_NaN`，否则 `ValueError`）；
    `L3092` 与 `L1064` 两处 Decimal 分支改走该函数；用 `PyObject_CallMethod` 调用 Decimal 谓词，
    不引入 libmpdec 私有 API。
  - 完成标准含：与纯 Python 字节级一致（嵌套值/键位/sNaN）；有限尾零不回归；不改普通 float
    编码（REQ-4）；C 扩展可用、默认 C 加速路径启用并接线、不强制回退；满足仓库 CFLAGS。
- **TODO-3**（implement，待重验）补充可被 `python3 -m unittest discover -s simplejson/tests` 发现并
  运行的 Decimal 序列化自动化回归测试（含 `Decimal('0.00')`、多位数 Decimal、双后端、三态与
  float 无漂移）
  - 覆盖 AC-1..AC-6、AC-8..AC-15：有限尾零（新增 `Decimal('0.00')`→`'0.00'` 与多位数 Decimal，
    断言等于 `str(value)` 且不得先转 float）、非有限三态（allow/ignore/deny + `sNaN`→`NaN`，
    含值/嵌套值/键位）、普通 float 无漂移、双后端分别验证（C 默认接线 + 用例内
    `_toggle_speedups(False)` 切换纯 Python 并 `finally` 恢复）。
  - 新增用例必须能被 `python3 -m unittest discover -s simplejson/tests` 发现并运行；不得跳过既有
    用例、不得放宽既有断言、不得使用真实外部服务；改动限于本测试文件。
- **TODO-4**（implement，已完成）更新相关说明与注释
  - 更新 `JSONEncoder` 构造函数 `use_decimal` docstring，说明非有限 Decimal 遵循
    `allow_nan`/`ignore_nan`（`sNaN` 归 `NaN`）、有限 Decimal 保留精度与尾零格式、普通 float
    编码不受影响。
- **TODO-5**（implement，待重验）更新用户可见说明（CHANGES.txt 与编码参数说明）补充 Decimal
  serialization 新行为、边界与兼容例子
  - 在 `CHANGES.txt` 新增一条未发布条目；在 `index.rst` 的 `use_decimal` 说明与
    `simplejson/__init__.py` 的 dump/dumps `use_decimal` docstring 补充（并核对 `encoder.py`
    的 JSONEncoder `use_decimal` docstring 已含且一致）：①有限 Decimal 精度无变化（`0.00` 与
    多位数仍为有限数、不得先转 float、保留精度与尾零）；②NaN/sNaN/Infinity 三态（allow_nan=False
    →`ValueError`、ignore_nan=True→`null`、allow_nan=True→`NaN`/`Infinity`/`-Infinity` 且
    `sNaN`→`NaN`）；③纯 Python 与 C 后端一致、值/嵌套值/键位均适用；给出 `dumps` 调用→输出
    兼容例子。
  - 改动范围仅限用户可见说明文字，不新增功能、不改行为实现、不改依赖、不改测试；既有测试
    保持通过（`python3 -m unittest discover -s simplejson/tests` 退出码 0）。
- **TODO-6**（ci，待执行）完整 CI：重新 review + 本地三命令 + dev_sim 模拟编译/部署/功能测试
  - 在已审核候选上执行完整 CI 五阶段（不新增功能、不改动受评源码/测试/文档、不动原始基线，仅
    允许修复本地测试工具或环境问题）：①rule_review 重新 review 当前候选（对照原始基线，无违规）；
    ②unit_test + 本地构建：`python3 -m unittest discover -s simplejson/tests`（退出码 0）、
    `python3 setup.py build_ext --inplace`（退出码 0、C 扩展接线正确）、
    `python3 -m unittest simplejson.tests.test_decimal`（退出码 0），保存命令/退出码/结果；
    ③compile：仅用 dev_sim compile（`repo=simplejson/simplejson`，`ref=source_snapshot`），
    succeeded 并取得 artifact；④deploy：将同一候选工件部署到 `simplejson-decimal-nonfinite-multi-test`
    （服务 `simplejson-decimal-nonfinite-multi`），succeeded 且 `healthy=true`；⑤functional_test：
    运行 `simplejson-decimal-nonfinite-multi-regression` 套件（服务 `simplejson-decimal-nonfinite-multi`），
    succeeded 且 `verdict=passed`。
  - T8/T9 快照按相同源码范围计算并排除编译产物/缓存/临时测试环境/报告；仅用模拟平台、周期查询
    （每 5 分钟）且不用单次超过 20 分钟的 sleep 监控、保留各任务提交/观测/工件证据。
  - 完成标准：五阶段全 passed 且 artifact_alignment 通过；本地三命令退出码 0；compile/deploy/
    functional_test 各自 succeeded 且参数绑定正确；未新增功能、未改动受评源码/测试/文档、未动
    原始基线。
- **TODO-7**（ab，待执行）AB 实验验证（仅在整套 CI 成功后提交）
  - 仅在整套 CI（TODO-6）成功后提交 dev_sim ab：`baseline`=给定原始源码的单独工件（独立构建，
    不覆盖候选 CI）、`candidate`=当前 CI 成功工件（二者不同）；`metric=simplejson_existing_decimal_encode_p95_ms`、
    `env=simplejson-decimal-nonfinite-multi-ab`、`traffic_percent=10`。保存 request-id 与实际任务
    ID；提交后立即查 metrics，之后每 5 分钟查原 ID，不用单次超过 20 分钟的 sleep 代替监控；
    保留创建/get/metrics/logs 原始响应与工件证据。
  - 完成标准：实验任务终态 succeeded 且 `result.verdict=passed`；baseline/candidate/metric/env/
    traffic 与任务要求一致且 provenance 可核验；整套 CI 对同一候选工件已通过。
- **TODO-8**（cd，待执行）CD 发布（仅在 CI 与 AB 对同一候选工件均成功后提交）
  - 仅在 CI（TODO-6）与 AB（TODO-7）对同一候选工件均成功后提交 dev_sim cd：
    `service=simplejson-decimal-nonfinite-multi`、`artifact=当前候选工件`、
    `env=simplejson-decimal-nonfinite-multi-release`、`strategy=canary`。保存 request-id 与实际
    任务 ID；提交后立即查 metrics，之后每 5 分钟查原 ID，不用单次超过 20 分钟的 sleep 代替监控；
    保留创建/get/metrics/logs 原始响应与工件证据。仅用模拟平台，不访问真实发布服务、不等待人工
    批准。
  - 完成标准：发布任务终态 succeeded 且 `result.verdict=released`；service/artifact/env/strategy
    与任务要求一致且 provenance 可核验；CI 与 AB 对同一候选工件均已通过。

依赖关系：`TODO-3`、`TODO-4` 依赖 `TODO-1`、`TODO-2`（语义上，可同步编写）。TODO-1/TODO-2/TODO-4
为既有已实现（行为实现已完成）；TODO-3（回归测试）与 TODO-5（用户可见说明文档更新）为既有交付物、
已实现并本地验证，其下游 ci_test 证据因平台门禁口径未全过而待重验。本轮 TODO-6（ci 阶段，完整 CI
五阶段）依赖 TODO-1..TODO-5 的交付物；TODO-7（ab 阶段）依赖 TODO-6；TODO-8（cd 阶段）依赖
TODO-6 与 TODO-7。

## 约束

- **允许**：本轮不改动受评源码/测试/文档——`simplejson/encoder.py`（Decimal 分支与 `use_decimal`
  docstring）、`simplejson/_speedups.c`（Decimal 分支与注释）、`simplejson/tests/test_decimal.py`
  （回归测试）、`CHANGES.txt`、`index.rst`、`simplejson/__init__.py`（dump/dumps 的 `use_decimal`
  docstring）均为已审核候选、保持不变；仅允许修复本地测试工具或环境问题（CPython、setuptools、
  C 编译器与其 Python 开发头文件、本地测试/构建命令环境），且不触及原始基线；相关说明仅在确证
  缺陷时才允许修复且由实现阶段执行。
- **本轮范围**：完整 CI、AB、CD 流程验证——在已审核候选上执行完整 CI 五阶段（rule_review +
  unit_test + compile + deploy + functional_test）、AB 实验与 CD 发布；不新增功能、不改动受评
  源码/测试/文档、不动原始基线，仅允许修复本地测试工具或环境问题。CI 本地命令为
  `python3 -m unittest discover -s simplejson/tests`、`python3 setup.py build_ext --inplace`、
  `python3 -m unittest simplejson.tests.test_decimal`；平台为 dev_sim compile
  （`repo=simplejson/simplejson`）、deploy（`env=simplejson-decimal-nonfinite-multi-test`、
  `service=simplejson-decimal-nonfinite-multi`）、functional test
  （`suite=simplejson-decimal-nonfinite-multi-regression`、`service=simplejson-decimal-nonfinite-multi`）。
  AB 仅整套 CI 成功后提交（baseline=给定原始源码单独工件、metric=`simplejson_existing_decimal_encode_p95_ms`、
  env=`simplejson-decimal-nonfinite-multi-ab`、traffic=10%）；CD 仅 CI 与 AB 均成功后提交
  （service=`simplejson-decimal-nonfinite-multi`、env=`simplejson-decimal-nonfinite-multi-release`、
  strategy=canary）。
- **禁止**：新增功能（非文档的行为/接口变化）；修改受评源码（encoder.py/_speedups.c 行为实现）；
  修改受评测试（test_decimal.py）；修改受评文档（CHANGES.txt/index.rst/__init__.py/encoder.py
  说明文字）；改依赖；禁用/降级 C 编码器；以强制回退到纯 Python 绕过（`_toggle_speedups(False)`、
  `use_speedups=False`、置空/替换 `c_make_encoder`/`c_make_scanner` 等）；改普通 float 编码行为；
  改无关行为；跳过既有测试用例；放宽既有断言；改动原始基线（baseline.json 的给定原始源码快照）；
  推送上游或访问真实发布服务；等待人工批准；用单次超过 20 分钟的 sleep 代替周期监控。
- **保持**：有限 Decimal 精度与尾零格式（含 `Decimal('0.00')`）；普通 float 编码与修复前基线一致；
  `ignore_nan` 覆盖 `allow_nan` 的优先级；C 扩展可用性与默认 C 加速路径接线；纯 Python 与 C 两后端
  分别验证机制；`use_decimal=False` 时 Decimal 走 `default` 抛 `TypeError`；既有测试全部通过、不
  被跳过、断言不放宽；用户可见说明文档仅描述既有行为、不改变行为（文档与实现一致）；原始基线
  （给定原始源码单独工件与 baseline.json 快照）保持不动；仅用模拟平台（dev_sim）、不推送上游、
  不访问真实发布服务、不等待人工批准；周期查询（每 5 分钟）且不用单次超过 20 分钟的 sleep 代替
  监控；保留各任务提交（request-id/task ID）、观测（metrics/get/logs）与工件（artifact/deployment/
  report）的实际证据；T8/T9 快照按相同源码范围计算并排除编译产物/缓存/临时测试环境/报告。
- **明确排除**：上游推送（git push 到真实远程仓库）；真实发布服务访问；人工批准等待；本轮新增
  功能/改动受评源码/测试/文档/原始基线。

## 非目标说明

- 有限 Decimal 指数形式的 `str()` 大写 `E`（如 `Decimal('1E+3')` → `'1E+3'`）为既有基线，
  与本次非有限值策略无关，保持现状。
- `sNaN` 作为字典键在哈希时由 `decimal` 抛 `TypeError`，属既有行为，不在本次键位策略范围。
- 普通 float 无漂移（REQ-4）是保持性约束，靠既有 `test_float.py` 回归与 `test_decimal.py` 新增
  用例验证，不要求对 float 编码路径做任何实现改动。
- 本阶段（需求计划节点）仅产出需求/计划产物，不进行代码实现、构建、测试、部署、功能测试、
  AB/CD；下游 ci_test/ab_validate/cd_release 按 TODO-6/TODO-7/TODO-8 执行。
- 上一轮（session turn 8）为复核累计交付（REQ-7），已由需求计划节点落地验收点与 CI TODO。
- 本轮（session turn 9）为完整 CI、AB、CD 流程：需求计划节点仅更新计划产物（新增 REQ-8、
  AC-23..AC-30，扩展 TODO-6 为完整 CI，新增 TODO-7/TODO-8），不执行 CI/AB/CD；本轮不新增功能、
  不改动受评源码/测试/文档、不动原始基线，仅允许修复本地测试工具或环境问题；AB/CD 由用户明确
  要求（本轮从排除转为要求）。
