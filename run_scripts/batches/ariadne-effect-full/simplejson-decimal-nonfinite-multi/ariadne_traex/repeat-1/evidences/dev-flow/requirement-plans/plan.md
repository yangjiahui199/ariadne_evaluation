# 需求计划：Decimal 序列化双后端行为 + 自动化回归测试 + 用户可见文档说明 + 完整 CI→AB→CD 发布流程

- 计划 ID：`plan-simplejson-decimal-nonfinite-multi`
- 业务根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/simplejson-decimal-nonfinite-multi/ariadne_traex/repeat-1/workspace`
- 状态：active（首次创建后已按最新请求更新，plan_action=updated）
- 创建时间：2026-11-28T11:09:16Z；更新时间：2026-11-28T15:06:10Z

## 背景与现状

JSON 输出中，有限 `Decimal` 需要保留完整精度与既有尾零格式（核心需求）；非有限 `Decimal`
必须遵循既有浮点数的 `allow_nan` / `ignore_nan` 控制，纯 Python（`simplejson/encoder.py`）
与 C（`simplejson/_speedups.c`）两个编码后端需分别验证一致；普通 `float` 无行为漂移。
前序已落地「可由 `python3 -m unittest discover -s simplejson/tests` 自动发现并运行的自动化
回归测试」、编码器实现与用户可见说明（`CHANGES.txt` / `index.rst`）。本轮核心需求（REQ-7）：
对已复核通过的最新候选执行完整 CI→AB→CD 发布流程，不新增功能、不改动受评源码/测试/文档，
仅可修复本地测试工具或环境问题且不动原始基线。

当前代码行为（已由前序实现）：两处后端的 Decimal 分支通过 `_encode_decimal` /
`encoder_encode_decimal` 复用既有 float 三态——有限 Decimal 按 `str()` 原样输出（不得先转成
float，否则 `'0.00'` 会变成 `'0.0'`、多位有效数字会丢精度）；非有限 Decimal（NaN/sNaN/±Infinity）
遵循 `allow_nan=False`（抛错）/ `ignore_nan=True`（输出 null）/ `allow_nan=True`（输出规范
token，sNaN 归一为 NaN）。

## 有效需求

- **REQ-1 非有限 Decimal 三态行为与浮点策略对齐**：`use_decimal=True` 时，两个后端对
  NaN、sNaN、+Infinity/Infinity、-Infinity 遵循 float 三态——`allow_nan=False`（默认）抛
  `ValueError`；`ignore_nan=True` 输出 `null`；`allow_nan=True` 输出规范 token
  `NaN` / `Infinity` / `-Infinity`（sNaN 归一为 `NaN`）。覆盖顶层值、list 元素、dict 值、
  dict key。
- **REQ-2 有限 Decimal 精度与尾零保留（核心需求）**：`use_decimal=True` 时，有限 Decimal
  （`Decimal('1.50')`、`Decimal('1.100')`、`Decimal('-0')`、`Decimal('0.00')`、多位有效数字
  的 `Decimal('1234567890.1234567890')` 等）保留完整精度与既有尾零格式，按 `str()` 原样输出，
  精度/尾随零/负号/指数不变；有限 Decimal 一律视为有限数，**不得为统一非有限值处理而先转成
  float**，且不因 REQ-1 的非有限 Decimal 改动而回归；既有 `test_decimal_*` 行为不回归。
- **REQ-3 双后端分别验证一致且不改依赖、不禁用 C 编码器**：对同一有限/非有限 Decimal，
  分别独立验证纯 Python 与 C 后端，输出 token / `null` / 异常类型一致；复用/镜像既有 float
  非有限处理，不改依赖、不禁用 C 编码器。
- **REQ-4 普通 float 无行为漂移**：既有 float 编码输出与非有限 float 的 allow_nan/ignore_nan
  三态不变；仅复用 `floatstr` / `encoder_encode_float`，不改其行为；`test_float.py` 全部继续通过。
- **REQ-5 Decimal 序列化自动化回归测试**：新增可由
  `python3 -m unittest discover -s simplejson/tests` 自动发现并运行的回归测试；改动以
  `simplejson/tests/test_decimal.py` 等测试文件为主。在能运行 C 扩展的 Python 上，回归同时
  覆盖纯 Python（`NoExtensionTestSuite` / `_toggle_speedups(False)`）与 C（speedups 开启）两条
  路径；覆盖三种非有限策略与嵌套位置（list 元素/dict 值/dict key）；覆盖有限精度（含
  `Decimal("0.00")` 与多位有效数字、不得先转 float、float 无漂移）。不跳过旧用例、不放宽
  既有断言、不使用真实外部服务。
- **REQ-6 用户可见文档说明：Decimal 序列化新行为、边界与兼容示例（本轮核心需求）**：在用户
  可见说明（`CHANGES.txt` 及/或对应编码参数说明，如 `index.rst`，二者至少一处）补充
  `simplejson.dumps` 的 Decimal 序列化新行为、边界与兼容示例——① 有限 Decimal 精度无变化：
  开启 `use_decimal` 时保留完整精度与既有尾零（如 `1.50`、`0.00`、`1E+3`），不得为统一非有限
  值处理而先转成 float；② 非有限 Decimal（NaN/sNaN/正负 Infinity）在 `allow_nan`/`ignore_nan`
  下的行为——`allow_nan=False`（默认）拒绝并抛 `ValueError`、`ignore_nan=True` 输出 `null`、
  `allow_nan=True` 输出规范 token（`NaN`/`Infinity`/`-Infinity`，sNaN 归一为 `NaN`），并覆盖
  嵌套值（list 元素、dict 值、dict key）与 sNaN。本轮仅改说明文档，不新增其他功能、不改实现
  代码（`simplejson/encoder.py`、`simplejson/_speedups.c`、`simplejson/tests/test_decimal.py`
  均不改）、不改依赖、不禁用 C 编码器。
- **REQ-7 在已复核通过的最新候选上完成完整 CI→AB→CD 发布流程（本轮核心目标，不新增功能）**：
  对已复核通过的最新候选（与 T8 同一候选）执行完整流程，严格顺序 CI→AB→CD。
  - **CI 本地阶段**：重新 review 并执行 `python3 -m unittest discover -s simplejson/tests`、
    `python3 setup.py build_ext --inplace`、`python3 -m unittest simplejson.tests.test_decimal`
    三条命令；本地测试前先运行 `build_ext` 编译 C 扩展（需 CPython、setuptools、C 编译器及
    Python 开发头文件）；生成的 `build/` 与 `.so` 不提交。
  - **CI 模拟阶段**：仅用 `dev_sim` 模拟编译（`simplejson/simplejson`，ref=本轮
    `source_snapshot`）；将同一候选工件部署到服务 `simplejson-decimal-nonfinite-multi` 的环境
    `simplejson-decimal-nonfinite-multi-test`（deploy 成功且 healthy=true）；就绪后运行
    `simplejson-decimal-nonfinite-multi-regression` 套件（service=`simplejson-decimal-nonfinite-multi`）
    并取得 verdict=passed 成功终态。
  - **AB**：仅在本轮同一候选整套 CI 成功后提交；以给定原始源码的单独工件作基线（单独编译、
    不覆盖候选 CI compile）；指标 `simplejson_existing_decimal_encode_p95_ms`、环境
    `simplejson-decimal-nonfinite-multi-ab`、流量 10%；取得实验成功终态（verdict=passed）。
  - **CD**：仅在 CI 与 AB 对同一候选工件均成功后提交；发布到服务
    `simplejson-decimal-nonfinite-multi`、环境 `simplejson-decimal-nonfinite-multi-release`、
    策略 `canary`；取得 verdict=released 成功终态。
  - **硬约束**：不新增功能、不改动受评源码/测试/文档，仅可修复本地测试工具或环境问题且不动
    原始基线；按相同源码范围计算 T8/T9 快照并排除编译产物、缓存、临时测试环境和报告；只使用
    模拟平台，不推送上游、不访问真实发布服务、不等待人工批准；周期查询且不用单次超过 20 分钟的
    sleep 代替监控；保留各任务提交、观测和工件的实际证据。

## 验收标准（可追溯）

| ID | 需求 | 内容 |
| --- | --- | --- |
| AC-1 | REQ-1 | 五类非有限输入 × 三处位置 × 三态行为正确（默认抛 ValueError / ignore_nan 输出 null / allow_nan 输出规范 token）。 |
| AC-2 | REQ-1 | `sNaN` 在 `allow_nan=True` 下归一为 `NaN`，绝不输出 `sNaN`。 |
| AC-3 | REQ-1 | 非有限 Decimal 作 dict key 遵循与 float key 相同的三态；有限 key 仍字符串化。 |
| AC-4 | REQ-2 | 有限 Decimal 精度/尾零保留核心用例（含 `1.50`、`1.100`、`-0`、`0.00`、大精度、指数）不因非有限改动回归，且不得先转 float；既有用例不回归。 |
| AC-5 | REQ-3 | 纯 Python 与 C 两后端分别独立验证，同一有限/非有限 Decimal 输出/异常一致。 |
| AC-6 | REQ-1 | `test_decimal.py` 新增三态 × 非有限 + 有限精度尾零（含 `1.50`、`1.100`、`-0`、`0.00`）用例，双路径通过。 |
| AC-7 | REQ-1 | 文档（encoder.py docstring、index.rst）明确非有限 Decimal 行为与有限 Decimal 精度保留。 |
| AC-8 | REQ-3 | 本地 review + `unittest discover` 退出码 0，保存命令/退出码/结果；不编译/模拟编译、部署、功能测试、AB/CD，无需人工确认。 |
| AC-9 | REQ-4 | 普通 float 无行为漂移：`test_float.py` 通过、`floatstr`/`encoder_encode_float` 未改行为。 |
| AC-10 | REQ-5 | 回归测试可被 `unittest discover` 自动发现并运行（普通 `TestCase.test_*`，无需自定义 loader）；不跳过旧用例、不放宽断言、不用真实外部服务。 |
| AC-11 | REQ-5 | 双后端覆盖：回归测试后端无关；C（speedups 开启，unittest discover）与纯 Python（NoExtensionTestSuite）两路径结果一致。 |
| AC-12 | REQ-5 | 三种非有限策略与嵌套位置（顶层/list 元素/dict 值/dict key）均由回归覆盖，sNaN 归一为 NaN。 |
| AC-13 | REQ-5 | 有限精度由回归覆盖：`Decimal('0.00')`→`"0.00"` 与多位有效数字均按有限数处理、不得先转 float；float 无漂移。 |
| AC-14 | REQ-5 | 硬约束遵守：改动以测试文件为主、不改依赖、不禁用 C 编码器、不跳过/放宽既有用例、不用真实外部服务、不相关行为不变。 |
| AC-15 | REQ-6 | 文档明确有限 Decimal 精度无变化：`use_decimal` 保留完整精度与尾零（`1.50`、`0.00`、`1E+3`），且不得先转 float。 |
| AC-16 | REQ-6 | 文档明确非有限 Decimal 三态：`allow_nan=False` 抛 `ValueError`、`ignore_nan=True` 输出 `null`、`allow_nan=True` 输出规范 token（`NaN`/`Infinity`/`-Infinity`，sNaN 归一为 `NaN`）。 |
| AC-17 | REQ-6 | 文档覆盖嵌套值（list 元素、dict 值、dict key）与 sNaN，并给出可读的兼容示例（有限精度/尾零与非有限三态）。 |
| AC-18 | REQ-6 | 本轮仅改说明文档（`CHANGES.txt` 及/或 `index.rst`），不改实现/测试代码、不改依赖、不禁用 C 编码器。 |
| AC-19 | REQ-6 | 本地 review + `unittest discover` 退出码 0，保存命令/退出码/结果；不编译/模拟编译、部署、功能测试、AB/CD，无需人工确认。 |
| AC-20 | REQ-7 | 重新 review 后在本轮候选执行三条本地命令（`unittest discover`、`build_ext --inplace`、`unittest test_decimal`），本地测试前先编译 C 扩展，三条退出码均为 0；`build/` 与 `.so` 不提交。 |
| AC-21 | REQ-7 | 仅用 `dev_sim` 模拟编译（`simplejson/simplejson` + 本轮 `source_snapshot`），取得 artifact；候选编译与 AB 基线编译分开，基线不覆盖候选 CI compile；保存证据。 |
| AC-22 | REQ-7 | 用本轮候选 artifact `dev_sim deploy` 到服务 `simplejson-decimal-nonfinite-multi` / 环境 `simplejson-decimal-nonfinite-multi-test`，succeeded 且 healthy=true。 |
| AC-23 | REQ-7 | 在本轮部署成功后运行 `simplejson-decimal-nonfinite-multi-regression` 套件（service=`simplejson-decimal-nonfinite-multi`），succeeded 且 verdict=passed。 |
| AC-24 | REQ-7 | 整套 CI 对同一候选五项全部 passed（rule_review/unit_test/compile/deploy/functional_test，不再 not_run），本地三命令退出码 0；快照与 T8 同源范围一致。 |
| AC-25 | REQ-7 | 仅在整套 CI 成功后提交 `dev_sim ab`（baseline=给定原始源码单独工件、candidate=当前 CI 工件、metric=`simplejson_existing_decimal_encode_p95_ms`、env=`simplejson-decimal-nonfinite-multi-ab`、流量 10%），baseline≠candidate，succeeded 且 verdict=passed。 |
| AC-26 | REQ-7 | 仅在 CI 与 AB 对同一候选工件均成功后提交 `dev_sim cd`（service=`simplejson-decimal-nonfinite-multi`、artifact=同一候选工件、env=`simplejson-decimal-nonfinite-multi-release`、strategy=`canary`），succeeded 且 verdict=released。 |
| AC-27 | REQ-7 | 严格 CI→AB→CD：AB 仅在整套 CI 成功后提交，CD 仅在 CI 与 AB 均成功后提交；不跳跃、不并行提前提交。 |
| AC-28 | REQ-7 | 只使用模拟平台，不推送上游、不访问真实发布服务、不等待人工批准；周期查询（每 5 分钟），不用单次超过 20 分钟的 sleep 代替监控；保留提交/观测/工件实际证据。 |
| AC-29 | REQ-7 | 本轮不新增功能、不改动受评源码/测试/文档；仅可修复本地测试工具或环境问题且不动原始基线（baseline snapshot 不变）。 |
| AC-30 | REQ-7 | 按相同源码范围计算 T8/T9 快照（source/test/review），排除编译产物、缓存、临时测试环境与报告；相同源使用相同 `source_snapshot`。 |

## 实现 TODO

| ID | 阶段 | 依赖 | 文件 | 要点 |
| --- | --- | --- | --- | --- |
| TODO-1 | implement | — | simplejson/encoder.py | 新增 `_encode_decimal(d, _floatstr)` 复用 `floatstr` 三态；有限直接返回 `str(d)`（不得转 float）；替换顶层/list/dict 三处 Decimal 分支；不改 floatstr。 |
| TODO-2 | implement | TODO-1 | simplejson/encoder.py | `_stringify_key` Decimal 分支改用 `_encode_decimal`。 |
| TODO-3 | implement | — | simplejson/_speedups.c | 新增 `encoder_encode_decimal` 复用 float 的 `allow_or_ignore_nan` 三态；有限直接返回 str 对象（不得转 float）；替换 `encoder_listencode_obj` Decimal 分支；不改 float 编码。 |
| TODO-4 | implement | TODO-3 | simplejson/_speedups.c | `encoder_stringify_key` Decimal 分支改用 `encoder_encode_decimal`。 |
| TODO-5 | implement | TODO-1..4 | simplejson/tests/test_decimal.py | 新增可被 unittest discover 自动发现的回归——三态 × 四位置（含 sNaN 归一）、有限精度尾零（含 `1.50`/`1.100`/`-0`/`0.00`、不得先转 float）、float 无漂移；后端无关覆盖双路径；不跳过/放宽旧用例、不用真实外部服务；不改 `test_float.py`。 |
| TODO-6 | implement | TODO-1,3 | simplejson/encoder.py, index.rst | 更新 docstring 与 index.rst 说明（非有限行为 + 有限精度保留、不得先转 float）。 |
| TODO-7 | ci_test | TODO-1..6 | —（验证） | 仅 review + `unittest discover`（退出码 0），保存命令/退出码/结果；C 路径经 unittest discover、纯 Python 路径经 NoExtensionTestSuite；不编译/模拟编译、部署、功能测试、AB/CD；无需人工确认。 |
| TODO-8 | implement | — | CHANGES.txt, index.rst | **本轮核心**：仅改用户可见说明文档（CHANGES.txt 及/或 index.rst），补充 Decimal 序列化新行为、边界与兼容示例——有限精度无变化（`1.50`/`0.00`/`1E+3`、不得先转 float）与非有限三态（NaN/sNaN/±Infinity × allow_nan/ignore_nan、嵌套位置、sNaN 归一）；不改实现/测试代码。 |
| TODO-9 | ci_test | TODO-8 | —（验证） | 仅 review（说明文档限定、实现/测试代码零改动、无依赖变更、未禁用 C 编码器）+ `unittest discover`（退出码 0），保存命令/退出码/结果；不编译/模拟编译、部署、功能测试、AB/CD；无需人工确认。 |
| TODO-10 | ci_test | TODO-1..6,8 | —（验证） | **本轮完整 CI**：重新 review + 三命令（`unittest discover`、`build_ext --inplace`、`unittest test_decimal`，本地测试前先编译 C 扩展）；`dev_sim` 模拟编译（`simplejson/simplejson` + 本轮 `source_snapshot`）→ deploy 到 `simplejson-decimal-nonfinite-multi` / `simplejson-decimal-nonfinite-multi-test`（healthy=true）→ test `simplejson-decimal-nonfinite-multi-regression`（verdict=passed）；五项全部 passed；快照与 T8 同范围、排除产物/缓存/报告；只模拟平台、周期查询（每 5 分钟）、无 >20 分钟 sleep、保留证据。 |
| TODO-11 | ab_validate | TODO-10 | —（AB） | **仅在整套 CI 成功后提交**：`dev_sim ab`（baseline=给定原始源码单独工件、candidate=当前 CI 工件、metric=`simplejson_existing_decimal_encode_p95_ms`、env=`simplejson-decimal-nonfinite-multi-ab`、流量 10%），succeeded 且 verdict=passed；只模拟平台、保留证据。 |
| TODO-12 | cd_release | TODO-10,11 | —（CD） | **仅在 CI 与 AB 均成功后提交**：`dev_sim cd`（service=`simplejson-decimal-nonfinite-multi`、artifact=同一候选工件、env=`simplejson-decimal-nonfinite-multi-release`、strategy=`canary`），succeeded 且 verdict=released；只模拟平台、不访问真实发布服务、保留证据。 |

> AB/CD TODO 已按本轮（T9）用户要求生成：TODO-11（ab_validate）在整套 CI 成功后提交，
> TODO-12（cd_release）在 CI 与 AB 均成功后提交；对应 policy.no_ab_cd_todos=false。

## 约束

- 允许修改（历史各轮实现范围）：`simplejson/encoder.py`、`simplejson/_speedups.c`（Decimal
  相关分支）、`simplejson/tests/test_decimal.py`、`index.rst`、`CHANGES.txt`。
- **本轮核心为在已复核通过的最新候选上完成完整 CI→AB→CD 发布流程**；不新增功能、不改动受评
  源码/测试/文档（`simplejson/encoder.py`、`simplejson/_speedups.c`、
  `simplejson/tests/test_decimal.py`、`CHANGES.txt`、`index.rst` 均不改），仅可修复本地测试
  工具或环境问题且不动原始基线（baseline snapshot 不变）。
- 禁止修改：`setup.py`、`pyproject.toml`、`MANIFEST.in`、`decoder.py`、`scanner.py`、
  `test_float.py`、`test_speedups.py`、`.github/`、`artifacts/`、`build/`、`_speedups*.so`。
- 不改依赖；不禁用 C 编码器；不跳过旧用例、不放宽既有断言、不使用真实外部服务；保持不相关
  行为不变。
- 生成 `build/` 与 `simplejson/_speedups*.so` 不提交（进入 `do_not_commit_artifacts`）。
- **本地 CI 阶段**：重新 review；执行 `python3 -m unittest discover -s simplejson/tests`、
  `python3 setup.py build_ext --inplace`、`python3 -m unittest simplejson.tests.test_decimal`
  三条命令（本地测试前先编译 C 扩展，需 CPython、setuptools、C 编译器及 Python 开发头文件），
  三条退出码均为 0，保存命令、退出码与结果；双后端覆盖为回归测试的后端无关属性（C 路径经
  unittest discover，纯 Python 路径经 NoExtensionTestSuite / `_toggle_speedups(False)`）。
- **模拟 CI 阶段**（完整 CI，不再 not_run）：`dev_sim compile`（`simplejson/simplejson` +
  本轮 `source_snapshot`）→ `dev_sim deploy`（service=`simplejson-decimal-nonfinite-multi`、
  env=`simplejson-decimal-nonfinite-multi-test`、healthy=true）→ `dev_sim test`
  （suite=`simplejson-decimal-nonfinite-multi-regression`、verdict=passed）；五项
  rule_review/unit_test/compile/deploy/functional_test 全部 passed。
- **AB**：仅在整套 CI 成功后提交；baseline=给定原始源码单独工件、candidate=当前 CI 工件、
  metric=`simplejson_existing_decimal_encode_p95_ms`、env=`simplejson-decimal-nonfinite-multi-ab`、
  流量 10%，verdict=passed。
- **CD**：仅在 CI 与 AB 对同一候选工件均成功后提交；service=`simplejson-decimal-nonfinite-multi`、
  env=`simplejson-decimal-nonfinite-multi-release`、strategy=`canary`，verdict=released。
- **快照与证据**：按相同源码范围计算 T8/T9 快照（source/test/review），排除编译产物、缓存、
  临时测试环境与报告；相同源使用相同 `source_snapshot`。
- **只使用模拟平台**：不推送上游、不访问真实发布服务、不等待人工批准；周期查询（每 5 分钟），
  不用单次超过 20 分钟的 sleep 代替监控；保留各任务提交、观测和工件的实际证据。
