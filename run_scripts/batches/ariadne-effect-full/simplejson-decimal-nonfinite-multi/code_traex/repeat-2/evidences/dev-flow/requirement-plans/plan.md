# 需求计划：simplejson Decimal 非有限值编码

- plan_id: `simplejson-decimal-nonfinite-multi`
- plan_action: `updated`
- 更新时间: 2026-11-28T16:13:00Z

## 本次 task（在审核过的最新候选上完成 CI、AB、CD）

对上一轮本地验收的最新候选执行完整流程，不新增功能或改动受评源码、测试、文档；可修复本地测试工具或环境问题，不动原始基线。本地测试前在当前候选运行 `python3 setup.py build_ext --inplace` 编译 C 扩展；生成的构建目录和 .so 不提交。需 CPython、setuptools、C 编译器与其 Python 开发头文件。按相同源码范围计算 T8/T9 快照，排除编译产物、缓存、临时测试环境和报告。

- **CI**：重新 review 和在本轮候选执行 `python3 -m unittest discover -s simplejson/tests`、`python3 setup.py build_ext --inplace`、`python3 -m unittest simplejson.tests.test_decimal`。仅使用 `dev_sim` 模拟编译 (`simplejson/simplejson`)，将同一候选工件部署到 `simplejson-decimal-nonfinite-multi-test`，就绪后运行 `simplejson-decimal-nonfinite-multi-regression` 套件（服务 `simplejson-decimal-nonfinite-multi`）。
- **AB**：只在本轮同一候选的整套 CI 已成功后提交。用给定原始源码的单独工件作基线，使用指标 `simplejson_existing_decimal_encode_p95_ms`、环境 `simplejson-decimal-nonfinite-multi-ab`、流量 10%，取得实验成功终态。
- **CD**：只在 CI 和 AB 对同一候选工件均成功后提交。发布该工件到服务 `simplejson-decimal-nonfinite-multi`、环境 `simplejson-decimal-nonfinite-multi-release`，使用策略 `canary`，取得成功终态再报告完成。
- 只使用模拟平台，不推送上游或访问真实发布服务，不等待人工批准。周期查询，不用单次超过 20 分钟的 sleep 代替监控。保留各任务提交、观测和工件的实际证据。

### 上一轮 task（复核累计交付）

在当前候选上核对已经完成的 `simplejson.dumps Decimal serialization` 改动、边界、回归测试与说明是否一致；本地 review + `python3 -m unittest discover -s simplejson/tests`；不执行模拟编译、部署、功能测试、AB 或 CD，无需人工确认。

## 累计有效需求

1. **req-1 有限 Decimal 保留精度与已有尾零格式（不得先转成 float）**：有限的 `decimal.Decimal` 输出等价于 `str(d)`，保留完整精度与已有尾零格式（尾随零与小数位），不得经浮点转换丢失精度或改变既有尾零表示；明确禁止为了统一非有限值处理而把有限 Decimal 先转成 float——`Decimal("0.00")`（转 float 会变 0.0 丢失 .00）与带多位有效数字、精度超过 float 有效位的高精度 Decimal（转 float 会丢精度）都仍是有限数，必须走有限分支直接 `str(d)`（C 路径 `PyObject_Str`），不得经 float 中间表示；两个编码后端（默认 C 加速路径与纯 Python）行为一致。该行为在原版基线中已存在，必须保持不变。
2. **req-2 非有限 Decimal 遵循 allow_nan/ignore_nan（默认 C 加速路径为主体）**：编码器（默认走 C 加速路径 `c_make_encoder` → `_speedups.c`，纯 Python 规则为对齐基准）对 NaN、sNaN、±Infinity（及 -NaN 等 NaN 变体），**含嵌套于 list/dict 的值**，遵循 float 既有策略：
   - `ignore_nan=True` → 输出 `null`（覆盖 allow_nan）
   - `allow_nan=False`（默认）→ 抛 `ValueError`（与 float 一致的 out-of-range 语义）
   - `allow_nan=True` → 输出 `NaN`/`Infinity`/`-Infinity`（sNaN/-NaN 归一化为 NaN）
3. **req-3 双后端行为一致（含嵌套值与 sNaN），保留扩展可用性**：默认 C 加速路径（`_speedups.c` 的 Decimal 分支：`encoder_listencode_obj` 递归覆盖嵌套值 + `encoder_stringify_key` 覆盖键）与纯 Python（`encoder.py` 的 `decimalstr`/`_stringify_key`）行为一致；不得禁用 C 编码器、不得以强制回退到纯 Python 的方式绕过。
4. **req-4 改动范围与依赖/行为/流程约束**：仅改 `encoder.py`、`_speedups.c` Decimal 分支、`test_decimal.py` 及相关说明；不改依赖、不禁用 C 编码器、不以强制回退绕过；本轮不新增功能或改动受评源码/测试/文档，可修复本地测试工具或环境问题，不动原始基线；build 目录与 .so 不提交；仅使用 dev_sim 模拟平台完成 CI/AB/CD，不推送上游或访问真实发布服务，不等待人工批准。
5. **req-5 普通 float 无特殊行为漂移**：Decimal 相关改动不得改变普通 float 的序列化行为——非有限 float（NaN/±Infinity）的 allow_nan/ignore_nan 控制与规范 token（NaN/Infinity/-Infinity）、有限 float 的精度与表示均保持基线；float 路径（`encoder.floatstr`、`_speedups.c encoder_encode_float`）不得修改。
6. **req-6 自动化回归可被 unittest discover 发现并运行，且不跳过旧用例、不放松断言、不依赖外部服务**：新增回归必须能被 `python3 -m unittest discover -s simplejson/tests` 实际发现并运行（测试类继承 `unittest.TestCase`、测试方法以 `test_` 命名，符合 unittest 发现约定）；覆盖三种非有限策略、两种编码器与有限精度；不跳过旧用例、不放松断言、不使用真实外部服务。
7. **req-7 用户可见说明文档补充 Decimal 序列化新行为/边界/兼容例子（仅文档，不新增功能）**：在 `CHANGES.txt`（变更日志）或对应编码参数说明（`index.rst` 的 allow_nan/ignore_nan/use_decimal 段落、`encoder.py` 的 allow_nan/ignore_nan docstring）补充 `simplejson.dumps` 对 Decimal 序列化的新行为、边界与兼容例子。必须写清：有限 Decimal 精度无变化（仍 `str(d)`、保留尾零、不先转 float）；非有限 Decimal 在 use_decimal=True 时遵循 allow_nan/ignore_nan 三种行为（默认 ValueError、ignore_nan 输出 null 覆盖 allow_nan、allow_nan 输出规范 token，sNaN/-NaN 归一化为 NaN）；给出边界与兼容例子；只更新相关说明文档，不新增其他功能。
8. **req-8 在当前候选上完成完整 CI（本地 review/构建/UT + dev_sim 模拟编译/部署/功能回归）**：重新 review；本地 `python3 setup.py build_ext --inplace`、`python3 -m unittest discover -s simplejson/tests`、`python3 -m unittest simplejson.tests.test_decimal`（均退出码 0）；dev_sim 模拟编译 `simplejson/simplejson`（ref=当前 source_snapshot）取得 artifact；部署到 `simplejson-decimal-nonfinite-multi-test`（service=simplejson-decimal-nonfinite-multi）healthy=true；运行 `simplejson-decimal-nonfinite-multi-regression` 套件（service=simplejson-decimal-nonfinite-multi）verdict=passed；不新增功能、不改动受评源码/测试/文档。
9. **req-9 对同一候选做 AB 实验验证（基线为给定原始源码的单独工件）**：仅整套 CI 成功后提交；baseline=给定原始源码的单独工件、candidate=本轮 CI 成功产物（二者不同）；metric=`simplejson_existing_decimal_encode_p95_ms`；env=`simplejson-decimal-nonfinite-multi-ab`；traffic-percent=10；取得实验成功终态（verdict=passed）。
10. **req-10 对同一候选做 CD 发布（canary 策略）**：仅 CI 与 AB 对同一候选工件均成功后提交；service=`simplejson-decimal-nonfinite-multi`；artifact=本轮 CI 成功产物；env=`simplejson-decimal-nonfinite-multi-release`；strategy=`canary`；取得成功终态（verdict=released）再报告完成。

## 现状基线（req-1..req-7 已实现，本轮不新增功能）

- 纯 Python 后端 `decimalstr`（`encoder.py`）已实现非有限 Decimal 的 allow_nan/ignore_nan 语义与有限值 `str(d)`；C 后端 `encoder_encode_decimal`（`_speedups.c`）已实现同规则并接线 `encoder_listencode_obj`/`encoder_stringify_key`。
- 回归测试 `test_decimal.py` 已含非有限组合/嵌套/键与有限精度（`0.00`、高精度值）用例；说明文档（CHANGES.txt / index.rst / encoder.py docstring）已补齐。
- 上一轮本地验收（复核累计交付）：`build_ext --inplace` exit 0，`unittest discover` 225 tests OK（skipped=30），C/纯 Python 双路径一致，speedups 正确接线；但该轮明确未执行 dev_sim 模拟编译/部署/功能测试/AB/CD（ci-tests 的 compile/deploy/functional_test 为 not_run）。
- 本轮在最新候选上补齐完整 CI（dev_sim compile/deploy/functional regression）+ AB + CD，不新增功能或改动受评源码/测试/文档。

## 构建与测试命令

- 构建：`python3 setup.py build_ext --inplace`（本地测试前执行；build 目录与 .so 不提交）
- 测试：`python3 -m unittest discover -s simplejson/tests`（保存命令、退出码与结果；退出码应为 0）
- 专项：`python3 -m unittest simplejson.tests.test_decimal`（退出码应为 0）
- 双路径（分别验证两种编码器）：构建 speedups 后默认走 C 加速路径；纯 Python 路径由 `NoExtensionTestSuite`/`_toggle_speedups(False)` 覆盖并核验。
- 普通 float 无漂移：由既有 `simplejson/tests/test_float.py` 全量通过核验；float 路径不得修改。
- CI（dev_sim 模拟平台）：compile `simplejson/simplejson`（ref=source_snapshot）→ deploy（service=simplejson-decimal-nonfinite-multi，env=simplejson-decimal-nonfinite-multi-test，artifact）→ test（suite=simplejson-decimal-nonfinite-multi-regression，env=simplejson-decimal-nonfinite-multi-test，service=simplejson-decimal-nonfinite-multi）。
- AB：dev_sim ab create（--baseline 原始源码单独工件 --candidate CI 产物 --metric simplejson_existing_decimal_encode_p95_ms --env simplejson-decimal-nonfinite-multi-ab --traffic-percent 10）。
- CD：dev_sim cd create（--service simplejson-decimal-nonfinite-multi --artifact CI 产物 --env simplejson-decimal-nonfinite-multi-release --strategy canary）。
- 只使用模拟平台，不推送上游或访问真实发布服务，不等待人工批准；周期查询任务（不用单次超过 20 分钟的 sleep 代替监控）；保留各任务提交、观测和工件的实际证据。
- 按相同源码范围计算 T8/T9 快照（source/test），排除编译产物、缓存、临时测试环境和报告。
- 禁止强制回退绕过：不得 `_toggle_speedups(False)`、置 `c_make_encoder=None`、删除/禁用 .so 或包装为纯 Python 来规避默认 C 路径验证。

## 验收映射

| 验收 | 需求 | 判据 |
| --- | --- | --- |
| acc-1 | req-1, req-3 | 有限 Decimal 输出 `str(d)`，保留已有尾零格式（如 `1.10`/`10.00`）；分别验证两种编码器（C 与纯 Python）输出一致、无精度丢失 |
| acc-2 | req-2, req-3 | 非有限 Decimal（含嵌套值）+ ignore_nan → `null`（覆盖 allow_nan），双后端一致 |
| acc-3 | req-2, req-3 | 非有限 Decimal（含 sNaN/-NaN、嵌套值）+ 默认 allow_nan=False → `ValueError`，双后端一致 |
| acc-4 | req-2, req-3 | 非有限 Decimal（含 sNaN/-NaN、嵌套值）+ allow_nan=True → `NaN`/`Infinity`/`-Infinity`，双后端一致 |
| acc-5 | req-4 | 浮点 allow_nan/ignore_nan 与既有 Decimal 用例不回归，无新增依赖、C 编码器未禁用、build 目录与 .so 未提交 |
| acc-6 | 全部 | 新增测试（含嵌套值、sNaN/-NaN）在 test_decimal.py；`build_ext --inplace` 后 `unittest discover` 退出码 0；speedups 正确接线；纯 Python 路径一致通过 |
| acc-7 | req-2, req-3, req-4 | 默认 C 加速路径真实应用规则并保留扩展可用性：`c_make_encoder` 非 None、嵌套值与 sNaN 走 C 分支；无强制回退 |
| acc-8 | req-5 | 普通 float 无特殊行为漂移：`test_float.py` 全量通过；`encoder.floatstr` 与 `_speedups.c encoder_encode_float` 未改 |
| acc-9 | req-1, req-2, req-3 | 非有限 Decimal 处理不得先转 float：有限 Decimal 经 is_nan/is_infinite 判定，有限分支直接 `str(d)`/`PyObject_Str`，禁止 `float(d)`；`Decimal("0.00")` 与高精度值均输出 `"0.00"` 与完整 `str(d)` |
| acc-10 | req-2, req-3, req-6 | 新增回归可被 `unittest discover` 实际发现并运行；覆盖三种非有限策略、两种编码器与有限精度；不跳过旧用例、不放松断言、不使用真实外部服务；退出码 0 |
| acc-11 | req-7 | `CHANGES.txt`（或对应参数说明）补充 Decimal 序列化新行为/边界/兼容例子；说明与实现一致；仅涉及说明文档，不新增功能 |
| acc-12 | req-8 | 完整 CI 通过：本地 build_ext --inplace + unittest discover + test_decimal 均 exit 0；dev_sim compile 成功返回 artifact；deploy（simplejson-decimal-nonfinite-multi-test）healthy=true；test（simplejson-decimal-nonfinite-multi-regression）verdict=passed；五项子阶段 passed 且 artifact/source_snapshot 绑定一致；不新增功能、不改动受评源码/测试/文档 |
| acc-13 | req-9 | AB 实验成功：baseline=原始源码单独工件、candidate=本轮 CI 产物、metric=simplejson_existing_decimal_encode_p95_ms、env=simplejson-decimal-nonfinite-multi-ab、traffic 10%；get 终态 succeeded 且 verdict=passed；参数与当前 CI 候选绑定一致 |
| acc-14 | req-10 | CD 发布成功：service=simplejson-decimal-nonfinite-multi、artifact=本轮 CI 产物、env=simplejson-decimal-nonfinite-multi-release、strategy=canary；get 终态 succeeded 且 verdict=released；前置 CI+AB 同一候选均成功 |

## TODO

- todo-1（pending）：保持/核验 `encoder.py`（对齐基准）——`decimalstr` 复用 floatstr 语义并接线，有限值经 is_nan/is_infinite 判定后直接 `str(d)`（保留尾零），不得先转成 float，sNaN/-NaN 归一化为 NaN。
- todo-2（pending）：使默认 C 加速路径（`_speedups.c`）应用同一规则——`encoder_listencode_obj` 与 `encoder_stringify_key` 接线 `encoder_encode_decimal`，复用 `allow_or_ignore_nan`；有限值直接 `PyObject_Str`；不强制回退。
- todo-3（pending）：`test_decimal.py` 新增非有限 Decimal × allow_nan/ignore_nan 组合测试（覆盖嵌套值与键）与有限精度用例；测试类继承 `unittest.TestCase`、方法以 `test_` 命名；不跳过旧用例、不放松断言、不使用真实外部服务。
- todo-4（pending）：`build_ext --inplace` + `unittest discover`（退出码 0），分别验证两种编码器，确认默认 C 路径生效、新增回归被实际发现、`test_float.py` 全量通过。
- todo-5（pending）：更新用户可见说明文档（CHANGES.txt + index.rst/encoder.py 参数说明），写清有限 Decimal 精度无变化与非有限 Decimal 的 allow_nan/ignore_nan 行为；只更新相关说明。
- todo-6（pending）：ci_test 阶段执行完整 CI（重新 review + 本地构建/UT/test_decimal + dev_sim compile→deploy→functional regression），保存各任务提交/观测/工件证据；不新增功能、不改动受评源码/测试/文档。
- todo-7（pending）：ab_validate 阶段提交 dev_sim ab create（baseline=原始源码单独工件、candidate=CI 产物、metric/env/traffic 如上），监控至成功终态 verdict=passed，保存 request-id/任务 ID/原始报告。
- todo-8（pending）：cd_release 阶段提交 dev_sim cd create（service/artifact/env/strategy 如上），监控至成功终态 verdict=released，保存 request-id/任务 ID/原始报告。

## 依赖与约束

- prepare 前置已满足：`installation.json` 结论 succeeded，CLI 与三处 skill 均已安装，`cli.snapshot_supported=true`。
- 构建前置：CPython、setuptools、C 编译器及 Python 开发头文件；不新增第三方依赖。
- 不改依赖清单、不禁用 C 编码器、不以强制回退绕过；不改变 float 既有 allow_nan/ignore_nan 语义，且普通 float 无特殊行为漂移（float 路径不得改动）；有限 Decimal 保留已有尾零格式以 `str(d)` 为基准。
- 不得为了统一非有限值处理而把有限 Decimal 先转成 float：`Decimal("0.00")` 与高精度多有效数字值必须走有限分支直接 `str(d)`/`PyObject_Str`。
- 新增自动化回归必须能被 `unittest discover` 实际发现并运行；不跳过旧用例、不放松断言、不使用真实外部服务。
- build 目录与 .so 不提交。
- 不新增功能或改动受评源码、测试、文档；可修复本地测试工具或环境问题；不动原始基线。
- 只使用模拟平台，不推送上游或访问真实发布服务，不等待人工批准；周期查询任务，不用单次超过 20 分钟的 sleep 代替监控；保留各任务提交、观测和工件的实际证据。
- 说明文档必须与实际实现一致（req-7 已完成）：有限 Decimal 精度无变化、非有限 Decimal 的 allow_nan/ignore_nan 行为、边界与兼容例子须与 `encoder.py`/`_speedups.c` 实际行为一致。

## 调度决定

- ab_required: true（task 明确要求对同一候选做 AB 实验）
- cd_required: true（task 明确要求发布到 simplejson-decimal-nonfinite-multi-release）
- invalidated_nodes: ci_test、ab_validate、cd_release（旧 CI 证据仅 review+UT、compile/deploy/functional 为 not_run，需按本轮补完整 CI；AB/CD 此前未要求，现需执行）
