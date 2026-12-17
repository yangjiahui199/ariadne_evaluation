# 需求与执行计划：simplejson.dumps Decimal serialization（含自动化回归、用户可见说明更新与完整 CI→AB→CD 流程）

- plan_id: `simplejson-decimal-nonfinite-fix`
- 业务根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/simplejson-decimal-nonfinite-multi/ariadne_traex/repeat-2/workspace`
- git 基线：`b5009f6`
- 状态：active（本阶段仅产出计划与门禁，不进入实现/CI/AB/CD 执行）

## 目标

对 `simplejson.dumps` 的 Decimal serialization 建立自动化回归：

1. 回归测试位于 `simplejson/tests` 下且能被 `python3 -m unittest discover -s simplejson/tests` 实际发现并执行；
2. 覆盖 C 加速路径与纯 Python 路径两种编码器并分别验证一致；
3. 非有限 Decimal（NaN、sNaN、Infinity、-Infinity）编码与既有浮点 `allow_nan`/`ignore_nan` 策略对齐（含嵌套列表/字典值及键）；
4. 有限 Decimal（含尾零如 `Decimal('0.00')`、`Decimal('1.2300')`）保留精度与既有尾零格式，不得为统一非有限处理先转 float；
5. 普通 float 输出与修复前一致，无行为漂移。

## 目标（历史轮：用户可见说明更新，仅文档）

6. 在 `CHANGES.txt` 和/或编码参数说明（`simplejson/encoder.py` 的 `JSONEncoder.__init__` docstring、`simplejson/__init__.py` 的 `dump`/`dumps` docstring 中 `allow_nan`/`ignore_nan`/`use_decimal` 说明）补充 `simplejson.dumps Decimal serialization` 的新行为、边界与兼容示例。
7. 仅改说明文档/文档字符串，不新增功能、不改依赖、不禁用 C 编码器、不修改无关逻辑。

## 目标（历史轮：最终一致性复核，只读 review + 本地 UT）

8. 对当前候选上已累计完成的 `simplejson.dumps Decimal serialization` 交付物做最终一致性复核（代码改动/边界行为/回归测试/说明文档四者一致）；若未发现缺陷则不新增功能或改动；完成后仅本地 review + `python3 -m unittest discover -s simplejson/tests` 并保存命令/退出码/结果。

## 目标（本轮 T9：完整 CI→AB→CD）

在 T8 已审核的最新候选上完成完整流程，不新增功能、不改受评源码/测试/文档、不动原始基线（仅允许修复本地测试工具或环境问题）：

9. **本地 CI**：重新 review 并执行 `python3 -m unittest discover -s simplejson/tests`、`python3 setup.py build_ext --inplace`、`python3 -m unittest simplejson.tests.test_decimal`，全部成功并保存命令/退出码/结果。
10. **CI 平台验证**：仅 `dev_sim` 模拟编译 `simplejson/simplejson`，将同一候选工件部署到 `simplejson-decimal-nonfinite-multi-test` 并就绪，运行 `simplejson-decimal-nonfinite-multi-regression` 套件（服务 `simplejson-decimal-nonfinite-multi`），取得成功终态。
11. **AB**：仅在整套 CI 成功后提交；以给定原始源码的单独工件为基线、指标 `simplejson_existing_decimal_encode_p95_ms`、环境 `simplejson-decimal-nonfinite-multi-ab`、流量 10%，取得实验成功终态。
12. **CD**：仅在 CI 与 AB 对同一候选工件均成功后，以 `canary` 策略发布到服务 `simplejson-decimal-nonfinite-multi`、环境 `simplejson-decimal-nonfinite-multi-release`，取得发布成功终态后再报告。

## 三策略

| 策略 | allow_nan | ignore_nan | 结果 |
| --- | --- | --- | --- |
| S1（默认） | False | False | 拒绝并抛 ValueError |
| S2 | 任意 | True | 输出 `null`（ignore_nan 覆盖 allow_nan） |
| S3 | True | False | 输出规范 token `NaN`/`Infinity`/`-Infinity` |

`sNaN` 按 NaN 处理（S1 拒绝、S2 `null`、S3 `NaN`），且不得因比较 sNaN 触发 `decimal.InvalidOperation`。覆盖顶层值及嵌套容器（列表元素、字典值）与字典键。

## 验收矩阵（AC-1，双后端均成立）

| | NaN | sNaN | Infinity | -Infinity |
| --- | --- | --- | --- | --- |
| S1 | ValueError | ValueError | ValueError | ValueError |
| S2 | null | null | null | null |
| S3 | NaN | NaN | Infinity | -Infinity |

容器维度：顶层值、列表元素 `[d]`、字典值 `{'v': d}`（另见 AC-2 字典键策略）。后端维度：C 加速器（`_speedups`）与纯 Python（`NoExtensionTestSuite`/`_toggle_speedups(False)`）均须成立。

## 有限 Decimal 精度与尾零（AC-3）

| 输入 | 期望输出 |
| --- | --- |
| `Decimal('1.0')` | `1.0` |
| `Decimal('10.00')` | `10.00` |
| `Decimal('1.1')` | `1.1` |
| `Decimal('1.2300')` | `1.2300` |
| `Decimal('0.00')` | `0.00` |
| `Decimal('1234567890.1234567890')` | `1234567890.1234567890` |
| `Decimal('500')` | `500` |

`use_decimal=False` 仍抛 `TypeError`，`use_decimal` 默认 `True`。有限 Decimal 不得被先转成 float。双后端均成立。

## float 无漂移（AC-5）

有限 float（1.5、2.0、0.0、-3.25）与非有限 float（`float('inf')`/`float('-inf')`/`float('nan')`）在三策略下输出与修复前一致；Decimal 改动不得触碰 `floatstr`（encoder.py）与 `encoder_encode_float`（_speedups.c）。双后端均成立。

## 双后端一致性（AC-6）与可发现性（AC-7）

C 加速路径（默认）与纯 Python 路径（`simplejson._toggle_speedups(False)` 后恢复）对同一输入输出逐字节一致；回归测试位于 `simplejson/tests`、测试方法 `test_` 前缀，`python3 -m unittest discover -s simplejson/tests` 实际发现并执行。

## 需求与验收

- REQ-1 非有限 Decimal 值编码对齐浮点策略（含嵌套列表/字典值，双后端）→ AC-1
- REQ-2 三策略语义且 ignore_nan 优先 → AC-1
- REQ-3 非有限 Decimal 键遵循同一策略（双后端）→ AC-2
- REQ-4 有限 Decimal 精度与尾零格式保留、不得先转 float、既有行为不变（双后端）→ AC-3
- REQ-5 范围/依赖/C 编码器/构建测试/不跳过/不放松/无外部服务/结束边界约束 → AC-4
- REQ-6 普通 float 输出与修复前一致（无行为漂移，双后端）→ AC-5
- REQ-7 C 加速路径与纯 Python 路径分别验证且结果一致 → AC-6
- REQ-8 回归测试位于 simplejson/tests 且可被 unittest discover 实际发现并执行 → AC-7
- REQ-9 用户可见说明补充 Decimal serialization 新行为/边界/兼容示例 → AC-8
- REQ-10 最终一致性复核（只读 review + 本地 UT，无缺陷则零改动）→ AC-9
- REQ-11 本地 CI（T9）：重新 review + 三条本地命令并保存命令/退出码/结果 → AC-10
- REQ-12 CI 平台验证（T9）：dev_sim 模拟编译/部署/回归取得平台成功终态 → AC-11
- REQ-13 AB（T9）：仅在整套 CI 成功后提交，给定 baseline/metric/env/流量 → AC-12
- REQ-14 CD（T9）：仅在 CI+AB 均成功后以 canary 发布 → AC-13
- REQ-15 CI→AB→CD 全程约束（仅模拟平台/周期监控/同源快照/不提交构建产物/严格顺序）→ AC-14

## TODO

- TODO-IMPL-1（`simplejson/encoder.py`，实现）：新增 `_decimalstr`，替换四处 Decimal 分支；有限 Decimal 保留 `str(value)` 精度/尾零且不先转 float；`floatstr` 不动。
- TODO-IMPL-2（`simplejson/_speedups.c`，实现）：新增 `encoder_encode_decimal`，替换两处 Decimal 分支；有限仍 `PyObject_Str`；`encoder_encode_float` 不动。
- TODO-TEST-1（`simplejson/tests/test_decimal.py`，测试）：非有限三策略×四类矩阵、键策略、有限尾零、float 无漂移；依赖 TODO-IMPL-1/2。
- TODO-TEST-2（`simplejson/tests/test_decimal.py`，测试）：双后端一致性（AC-6/AC-7）；依赖 TODO-IMPL-1/2、TODO-TEST-1。
- TODO-IMPL-3（`CHANGES.txt` + docstring，实现/文档）：补充 Decimal serialization 说明（AC-8）。
- TODO-VERIFY-1（只读 review + 本地 UT，verify）：最终一致性复核（AC-9）；依赖 TODO-IMPL-1/2/3、TODO-TEST-1/2。
- TODO-CI-1（本地 CI，ci）：重新 review + `unittest discover`/`build_ext --inplace`/`test_decimal` 三命令并保存命令/退出码/结果（AC-10）；依赖无。
- TODO-CI-2（平台 CI，ci）：dev_sim 模拟编译/部署/回归（AC-11）；依赖 TODO-CI-1。
- TODO-AB-1（AB 实验，ab）：仅在整套 CI 成功后提交（AC-12）；依赖 TODO-CI-1、TODO-CI-2。
- TODO-CD-1（CD 发布，cd）：仅在 CI+AB 均成功后以 canary 发布（AC-13）；依赖 TODO-CI-1、TODO-CI-2、TODO-AB-1。

## 依赖

- DEP-1：标准库 `decimal`（不新增/不修改第三方依赖）。
- DEP-2：setuptools + C 编译器 + Python 开发头文件（`build_ext --inplace`）。
- DEP-3：dev_sim 模拟平台 CLI（compile/deploy/test/ab/cd/snapshot），仅模拟平台，不推送上游/不访问真实发布服务。

## 约束

- 改动仅限：`simplejson/encoder.py`、`simplejson/_speedups.c`（仅 Decimal 相关分支）、`simplejson/tests/test_decimal.py` 及相关说明。
- 回归测试须位于 `simplejson/tests` 下且能被 `python3 -m unittest discover -s simplejson/tests` 实际发现并执行。
- 有限 Decimal 不得为统一非有限处理先转 float。
- 不跳过旧用例、不放松既有断言、不使用真实外部服务；不得修改依赖；不得禁用 C 编码器；普通 float 输出无漂移。
- 本地测试前运行 `python3 setup.py build_ext --inplace`；`build/` 目录与 `*.so` 不提交。
- 全程无需人工确认。

### T9 CI→AB→CD 轮约束

- 仅使用模拟平台 `dev_sim`，不推送上游、不访问真实发布服务、不等待人工批准。
- 周期查询监控：提交/接手后立即查 metrics，续查每 5 分钟一次，单次 sleep 不超过 20 分钟，不用后台脚本轮询代替监控；以 CLI status/get 终态为准。
- T8/T9 快照按相同源码范围（`artifacts/dev-flow/worktree/scope.json` 的 source/test/review）计算，排除编译产物、缓存、临时测试环境与报告（`build/`、`dist/`、`coverage`、`artifacts`、`.dev_sim_data` 等）；对确认相同的源使用相同 `source_snapshot`。
- `build/` 目录与 `*.so` 不提交。
- 严格依赖顺序 CI→AB→CD：AB 仅在整套 CI 成功后提交；CD 仅在 CI 与 AB 对同一候选工件均成功后提交。
- 覆盖率：任务未给定阈值，按真实测量口径报告，不编造达标、不放宽口径。
- 本 requirement_plan 阶段仅产出需求/计划/门禁产物并自愈至门禁通过，不执行下游实现、CI、AB 或 CD。
