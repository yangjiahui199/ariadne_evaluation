# 需求与执行计划：Decimal 非有限值遵循 allow_nan/ignore_nan 控制（默认 C 路径）＋ 在审核过的最新候选上完成 CI/AB/CD

- plan_id: `simplejson-decimal-nonfinite-multi`
- plan_action: `updated`（本轮在「复核累计交付」通过的同一候选上，把执行范围从「仅 review+UT」调整为「完整 CI + AB + CD」；R1-R7/AC1-AC12/T1-T4/C1-C4/C6-C9 保留，C5 按本轮要求改写，新增 R8-R11/AC13-AC16/T5-T7/C10-C11，ab_required/cd_required 由 false 改为 true）
- project_root: `/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/simplejson-decimal-nonfinite-multi/code_traex/repeat-1/workspace`
- business_root: `simplejson/`

## 背景

JSON 输出中有限 Decimal 需要保留精度；非有限 Decimal 必须遵循已有浮点的
allow_nan/ignore_nan 控制。前序轮次已完成：把同一规则应用到**默认 C 加速路径**
（含嵌套值与 sNaN），保留扩展可用性、不以强制回退绕过；有限 Decimal 保留精度与
尾零格式、普通 float 无漂移、分别验证两种编码器；补上可由 `python3 -m unittest
discover -s simplejson/tests` 实际发现并运行的回归；更新用户可见说明
（CHANGES.txt/index.rst）。上一轮「复核累计交付」已逐项 review 并通过本地 UT
（build_ext --inplace + unittest discover + _cibw_runner + 纯 Python test_decimal 均
通过），未发现缺陷、未做改动。

本轮不再新增功能或改动受评源码/测试/文档，而是在该审核过的最新候选上推进完整平台
流程：**CI（本地 review+UT + dev_sim 模拟 compile/deploy/functional regression）→
AB → CD**。只使用模拟平台，不推送上游、不访问真实发布服务、不等待人工批准。

## 需求

实现类需求（R1-R7，均 active，本轮不调整）：

- **R1** 有限 Decimal 保留完整精度与已有尾零格式（`str(Decimal)` 语义；`0.00` 与
  多位有效数字不先转 float），双后端一致。
- **R2** 非有限 Decimal 值（含 sNaN，含嵌套值）在默认 C 路径遵循浮点
  allow_nan/ignore_nan：`ignore_nan=True`→null；否则默认 `allow_nan=False` 抛
  ValueError；`allow_nan=True` 输出规范 token（NaN 变体统一 `NaN`，±Infinity 为
  `Infinity`/`-Infinity`），C 与纯 Python 一致。
- **R3** 非有限 Decimal 键对齐 float 键的 allow_nan/ignore_nan 控制（sNaN 统一
  `NaN`；可构造范围以 Python 哈希限制为准），双后端一致。
- **R4** 保留扩展可用性：直接改 `_speedups.c` 的 Decimal 分支，不禁用/不绕过 C
  编码器，wiring 检查（`c_make_encoder is make_encoder` 等）成立。
- **R5** 普通 float 无行为漂移（floatstr 与 encoder_encode_float 不改）。
- **R6** 回归可由 unittest discover 发现并运行（标准 TestCase，不跳过旧用例、不放松
  断言、不联网），覆盖双后端/三种非有限策略/有限精度。
- **R7** 用户可见说明（CHANGES.txt/index.rst）补充 Decimal 序列化新行为、边界与兼容
  例子，只更新说明、不新增其他功能。

本轮新增平台流程需求：

- **R8（active）** 完整 CI：本地 review + `python3 setup.py build_ext --inplace`
  （构建目录与 .so 不提交）+ `python3 -m unittest discover -s simplejson/tests` +
  `python3 -m unittest simplejson.tests.test_decimal`；随后仅用 dev_sim 模拟编译
  （repo `simplejson/simplejson`，ref=候选源码快照），将同一候选工件部署到
  `simplejson-decimal-nonfinite-multi-test`（服务 `simplejson-decimal-nonfinite-multi`），
  就绪后运行 `simplejson-decimal-nonfinite-multi-regression` 套件；compile（产出工件）、
  deploy（healthy=true）、functional（verdict=passed）全部成功终态并保留证据。
- **R9（active）** AB：仅在本轮同一候选整套 CI 成功后提交；baseline=给定原始源码的
  单独工件，candidate=本次 CI 同一候选工件，指标
  `simplejson_existing_decimal_encode_p95_ms`、环境 `simplejson-decimal-nonfinite-multi-ab`、
  流量 10%，取得实验成功终态（verdict=passed）。baseline 与 candidate 不同。
- **R10（active）** CD：仅在 CI 与 AB 对同一候选工件均成功后提交；发布该工件到服务
  `simplejson-decimal-nonfinite-multi`、环境 `simplejson-decimal-nonfinite-multi-release`、
  策略 `canary`，取得发布成功终态（verdict=released）再报告完成。
- **R11（active）** 流程与证据：只使用 dev_sim 模拟平台（不推送上游/不访问真实发布
  服务/不等待人工批准）；平台任务每 5 分钟由 Agent 单次查询 metrics/status/get/logs，
  不用脚本/后台循环/定时命令，不用单次超 20 分钟 sleep；保留各任务提交、观测与工件
  证据；本轮不新增功能、不改动受评源码/测试/文档（可修复本地测试工具或环境问题，
  不动原始基线）；按相同源码范围计算快照并排除编译产物/缓存/临时测试环境/报告。

## 验收点

| ID | 关联需求 | 说明 |
| --- | --- | --- |
| AC1 | R1 | 有限 Decimal str 输出原样保留（`1.10`/`0.00`/`10.00`/长精度），保留尾零。 |
| AC2 | R2 | `allow_nan=True` 规范 token：`NaN`→`NaN`、`sNaN`/`-sNaN`→`NaN`、±Infinity。 |
| AC3 | R2 | 默认 `allow_nan=False` 对 NaN/sNaN/-sNaN/±Infinity 抛 `ValueError`。 |
| AC4 | R2 | `ignore_nan=True` 对 NaN/sNaN/-sNaN/±Infinity 输出 `null` 且覆盖 `allow_nan`。 |
| AC5 | R2,R3,R4 | 双后端（默认 C 与纯 Python）各自独立验证，非有限 Decimal 值/键/嵌套一致。 |
| AC6 | R3 | 非有限 Decimal 键对齐 float 键（NaN/sNaN→`NaN`，ignore→`null`，默认抛异常）。 |
| AC7 | R1,R2,R3 | 无回归：有限 Decimal 行为不变、依赖与无关行为不变、既有测试全量通过。 |
| AC8 | R4 | 扩展可用性保留：build_ext 后 wiring 成立，未改 REQUIRE_SPEEDUPS 语义、未强制回退。 |
| AC9 | R5 | 普通 float 无漂移：test_float.py 全量通过，floatstr/encoder_encode_float 未改。 |
| AC10 | R1 | `0.00` 与多位有效数字仍为有限数，不先转 float（基于 is_nan()/is_infinite() 判定）。 |
| AC11 | R6,R1,R2,R3 | 回归可由 unittest discover 实际发现并运行，双后端/三策略/有限精度覆盖，命令/退出码/结果保存。 |
| AC12 | R7,R1,R2,R3 | 说明（CHANGES.txt/index.rst）与实现一致、边界与兼容例子齐全，仅改说明无代码新增。 |
| AC13 | R8,R11 | 完整 CI：本地三命令 exit 0；dev_sim compile（simplejson/simplejson）产出工件；deploy 到 `simplejson-decimal-nonfinite-multi-test` healthy=true；`simplejson-decimal-nonfinite-multi-regression`（服务 `simplejson-decimal-nonfinite-multi`）verdict=passed；任务 ID/工件/部署/报告按 CLI 原值保存。 |
| AC14 | R9,R11 | AB：baseline=原始源码单独工件、candidate=CI 同一工件、metric=`simplejson_existing_decimal_encode_p95_ms`、env=`simplejson-decimal-nonfinite-multi-ab`、traffic 10%，verdict=passed；提交前整套 CI 已成功。 |
| AC15 | R10,R11 | CD：artifact=同一工件、service=`simplejson-decimal-nonfinite-multi`、env=`simplejson-decimal-nonfinite-multi-release`、strategy=canary，verdict=released；提交前 CI 与 AB 均已成功。 |
| AC16 | R11 | 流程合规：不推送上游/不访问真实发布服务/不等待人工批准；周期查询（5 分钟/次，无单次超 20 分钟 sleep）；证据完整；不新增功能或改动受评源码/测试/文档；快照排除编译产物/缓存/临时环境/报告。 |

## TODO

实现项（T1-T4，均 pending，本轮不新增/不调整，implementation 已按代码依据覆盖 R1-R7）：

- **T1**（R2,R3）`simplejson/encoder.py` 纯 Python 后端 Decimal 分支。
- **T2**（R2,R3,R4）`simplejson/_speedups.c` 默认 C 路径 Decimal 分支。
- **T3**（R1,R2,R3,R4,R5,R6）`simplejson/tests/test_decimal.py` 新增回归。
- **T4**（R1,R2,R3,R7，依赖 T1/T2）用户可见说明（CHANGES.txt/index.rst）。

平台流程项（本轮新增）：

- **T5**（R8,R11，依赖 T1-T4，type=ci_test）完整 CI：本地 review + build_ext + unittest
  discover + test_decimal；dev_sim compile（repo `simplejson/simplejson`，ref=候选源码
  快照）→ deploy（env `simplejson-decimal-nonfinite-multi-test`，service
  `simplejson-decimal-nonfinite-multi`）→ test（suite
  `simplejson-decimal-nonfinite-multi-regression`，env `simplejson-decimal-nonfinite-multi-test`，
  service `simplejson-decimal-nonfinite-multi`）；同一候选工件原样传递，全部成功终态并
  保留证据。
- **T6**（R9,R11，依赖 T5，type=ab_validate）AB：baseline=原始源码单独工件、
  candidate=CI 同一候选工件、metric=`simplejson_existing_decimal_encode_p95_ms`、
  env=`simplejson-decimal-nonfinite-multi-ab`、traffic-percent=10，verdict=passed。
- **T7**（R10,R11，依赖 T5,T6，type=cd_release）CD：artifact=同一候选工件、
  service=`simplejson-decimal-nonfinite-multi`、env=`simplejson-decimal-nonfinite-multi-release`、
  strategy=canary，verdict=released。

## 约束

实现范围（保留）：**C1** 业务代码仅限 encoder.py/_speedups.c Decimal 分支/
test_decimal.py/说明文档；**C2** 不改依赖；**C3** 不禁用/绕过 C 编码器；**C4**
float 无漂移、不相关行为不变；**C6** 有限 Decimal 不先转 float；**C7** 回归为标准
TestCase、可由 discover 发现、不跳过旧用例；**C8** 不放松断言、不联网；**C9** 说明
文档轮次仅更新说明、不新增其他功能。

本轮调整/新增：**C5**（改写）验证流程为本地 review + `python3 setup.py build_ext
--inplace` + `python3 -m unittest discover -s simplejson/tests` + `python3 -m unittest
simplejson.tests.test_decimal`，随后按 R8-R10 用 dev_sim 完成 compile/deploy/functional
test/AB/CD（覆盖上一轮「仅 review+UT、不执行 AB/CD」的限制）；**C10** 只使用 dev_sim
模拟平台、每 5 分钟由 Agent 单次查询、不用脚本/后台循环、不用单次超 20 分钟 sleep、
保留证据；**C11** 本轮不新增功能/不改动受评源码/测试/文档（可修复本地工具或环境问题，
不动原始基线），快照排除编译产物/缓存/临时测试环境/报告，构建目录与 .so 不提交。

## 依赖与测试口径

- prepare 已成功：`artifacts/dev-flow/prepare/installation.json`（cli installed +
  snapshot_supported=true；codex/claude-code/traex 三处 skill installed）。
- 本地 CI：`python3 setup.py build_ext --inplace` → `python3 -m unittest discover -s
  simplejson/tests` → `python3 -m unittest simplejson.tests.test_decimal`（需 CPython、
  setuptools、C 编译器与 Python 开发头文件；构建目录与 .so 不提交；纯 Python 后端经
  `_toggle_speedups(False)` 或 NoExtensionTestSuite 验证）。
- dev_sim 模拟平台参数：
  - CI compile：repo `simplejson/simplejson`、ref=候选源码快照、target default；
    deploy：service `simplejson-decimal-nonfinite-multi`、artifact=compile 工件、env
    `simplejson-decimal-nonfinite-multi-test`；functional：suite
    `simplejson-decimal-nonfinite-multi-regression`、env `simplejson-decimal-nonfinite-multi-test`、
    service `simplejson-decimal-nonfinite-multi`。
  - AB：baseline=原始源码单独工件、candidate=CI 同一候选工件、metric
    `simplejson_existing_decimal_encode_p95_ms`、env `simplejson-decimal-nonfinite-multi-ab`、
    traffic-percent=10。
  - CD：service `simplejson-decimal-nonfinite-multi`、artifact=同一候选工件、env
    `simplejson-decimal-nonfinite-multi-release`、strategy `canary`。
- 快照：`dev_sim snapshot`（口径见 `.code_flow/shared/worktree_snapshot.md`），按相同
  源码范围计算，排除编译产物（build/、*.so、*.o 等）、缓存、临时测试环境与报告。

## 保护路径

- `setup.py`、`pyproject.toml`、`.github/`、`simplejson/_speedups_scan.h`。

## 调度决定

- `ab_required = true`（本轮明确要求 AB：R9/AC14/T6）
- `cd_required = true`（本轮明确要求 CD：R10/AC15/T7）

## 失效范围

`invalidated_nodes = ["ci_test", "ab_validate", "cd_release"]`：

- `ci_test`：上一轮 gate 仅 `rule_review` 与 `unit_test` 通过、`compile/deploy/functional_test`
  为 not_run；本轮新增 R8 要求完整 CI，须重验（含 dev_sim compile/deploy/functional）。
- `ab_validate` / `cd_release`：上一轮 ab_required=false、cd_required=false，未执行；
  本轮改为 true，须按 R9/R10 执行并核验。
- `implement` 不受影响：本轮不新增功能、不改动受评源码/测试/文档，T1-T4 的代码依据
  与实现门禁仍有效，无需重做。
