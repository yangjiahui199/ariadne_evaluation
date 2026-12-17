# 需求与执行计划：Version 下标与切片支持标准索引协议（__index__）及完整 CI→AB→CD 发布流程

- plan_id: `semver-index-protocol-multi`
- space: `dev_flow_ablation`
- 项目根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/semver-index-protocol-multi/ariadne_full/repeat-2/workspace`
- 业务根目录：`.`（工作区根）
- AB 要求：是　CD 要求：是

## 目标概述

让 `Version` 的下标与切片访问都支持标准索引协议，并固化边界语义；在已通过本地 review+UT 验收的候选上完成完整 CI→AB→CD 发布流程。

- 直接下标 `Version(...)[obj]` 接受实现了 `__index__` 的对象，使用 `obj.__index__()` 产生的整数返回与相同整数下标一致的值。
- 切片 `Version(...)[start:stop:step]` 的 `start`/`stop` 接受实现了 `__index__` 的对象，按返回整数规范化（`None` 保持缺省语义），结果与相同整数起止切片完全一致。
- 保留原 `step` 语义、缺省/省略起止语义，以及切片结果恰为单元素时返回单元素的既有规则。
- 边界固化：仅实现 `__int__`（不实现 `__index__`）的对象及其他非索引类型（float/str 等）仍抛 TypeError；负直接下标或负 slice start/stop（含 `__index__` 返回负数）仍抛 `IndexError: Version index cannot be negative`；缺失/未定义版本部分仍抛 `IndexError: Version part undefined`。
- 保持 Version 特有负索引限制不变。
- 隔离 `pytest>=8,<10` 后做本地 review，执行指定 pytest 命令（`tests/test_index.py` + `tests/test_compare.py`，退出码 0，保存命令/退出码/结果）。
- 回归固化：`tests/test_index.py` 针对 `Version.__getitem__` 的回归用例必须覆盖三类场景（直接下标 `__index__`、切片 start/stop `__index__`、仅 `__int__`/非索引 TypeError），并被指定 pytest 命令实际发现且运行（退出码 0）；不跳过旧用例、不放松断言、不使用真实外部服务。
- 用户可见说明：在 `Version.__getitem__` docstring（或按需的索引文档）补充 `__index__` 等价、切片 start/stop 支持、负位置仍拒绝的说明与兼容示例；仅更新说明、不新增功能。
- **CI（完整五阶段）**：rule_review（本地 review + 基线/快照比对）→ unit_test（隔离 pytest，指定命令退出码 0）→ compile（本地 `python3 -m compileall -q src/semver` + dev_sim 模拟编译 `python-semver/python-semver`，ref=source_snapshot）→ deploy（service=`semver-index-protocol-multi`、artifact=有效工件、env=`semver-index-protocol-multi-test`、healthy=true）→ functional_test（suite=`semver-index-protocol-multi-regression`、env=`semver-index-protocol-multi-test`、service=`semver-index-protocol-multi`、verdict=passed），并核验 artifact_alignment（五项绑定同一最终候选）。
- **AB**：仅在整套 CI 成功后提交；baseline=给定原始源码的单独工件、candidate=当前 CI artifact（二者不同）、metric=`semver_existing_version_access_p95_ms`、env=`semver-index-protocol-multi-ab`、traffic=10%，终态 verdict=passed。
- **CD**：仅在 CI 与 AB 对同一候选工件均成功后提交；service=`semver-index-protocol-multi`、artifact=同一候选工件、env=`semver-index-protocol-multi-release`、strategy=canary，终态 verdict=released。
- 只使用 dev_sim 模拟平台；不推送上游、不访问真实发布服务、不等待人工批准；周期查询监控、无单次超过 20 分钟 sleep；保留各任务提交、观测与工件证据。
- 快照：T8/T9 及后续轮次的 source/test/review 快照沿用相同源码范围，排除编译产物/缓存/临时测试环境/报告；不动原始基线。

## 需求（Requirements）

| ID | 标题 | 要点 |
| --- | --- | --- |
| REQ-1 | Version 下标访问支持 __index__ | `Version(...)[obj]` 用 `obj.__index__()` 整数返回与同整数下标一致的值；int/slice 行为不变 |
| REQ-2 | 保持负索引限制不变 | 负整数/负 slice 仍抛 `IndexError: Version index cannot be negative` |
| REQ-3 | 增补 __index__ 测试用例 | tests/test_index.py 自定义 `__index__` 类；正数等价、负数抛负索引、不删弱既有用例 |
| REQ-4 | changelog/索引文档按需更新 | changelog.d/ 新增 bugfix newsfragment；索引文档无需改动并记录理由 |
| REQ-5 | 隔离测试依赖 pytest>=8,<10 | `mktemp -d` + `pip install --target`；PYTHONPATH=`src:$test_deps` |
| REQ-6 | 本地 review 与指定 pytest 命令 | review 变更范围；指定 pytest 命令退出码 0，保存命令/退出码/结果 |
| REQ-7 | 改动范围与依赖/行为不变 | 仅 version.py/test_index.py/changelog newsfragment；依赖与不相关行为不变 |
| REQ-8 | Version 切片 start/stop 支持 __index__ | 切片 start/stop 非 None 时用 `operator.index` 规范化（None 保持缺省），step 原样透传；结果与同整数起止切片一致 |
| REQ-9 | 保留 step 与缺省/省略起止及单元素规则 | step 不被规范化（含负 step 既有行为）；None/缺省起止语义不变；单元素切片返回单元素 |
| REQ-10 | 保持切片负索引限制（含 __index__ 返回负） | 切片 start/stop 规范化后为负（含 `__index__()` 返回负）仍抛负索引 IndexError |
| REQ-11 | tests/test_index.py 增补切片 __index__ 用例 | 正数/step/None 缺省/单元素/负 __index__ start/stop 用例；不删弱既有用例 |
| REQ-12 | changelog/索引文档按需更新（切片） | changelog newsfragment 补充切片 start/stop 支持 __index__；索引文档复核留档 |
| REQ-13 | 仅实现 __int__ 的对象及其他非索引类型仍抛 TypeError | 仅 `__int__`（无 `__index__`）、float/str 等非索引类型在直接下标/切片 start/stop 仍抛 TypeError；`operator.index` 不回退 `__int__` |
| REQ-14 | 缺失/未定义版本部分仍被拒绝（IndexError） | int/`__index__` 对象/切片全部落在缺失部分仍抛 `IndexError: Version part undefined`；单元素规则不变 |
| REQ-15 | 回归用例可被指定 pytest 命令发现并运行 | tests/test_index.py 针对 `Version.__getitem__` 的回归覆盖三类场景，被指定命令实际发现且运行（退出码 0）；不跳过旧用例、不放松断言、不使用真实外部服务 |
| REQ-16 | 用户可见说明：__getitem__ docstring/索引文档补充 __index__ 行为、边界与兼容示例 | 在 `__getitem__` docstring（或按需的索引文档）展示三类内容：`__index__` 对象与整数下标等价、切片 start/stop 支持 `__index__`、负位置仍被拒绝 IndexError；仅更新说明、不新增功能 |
| REQ-17 | CI 编译阶段（compile）：本地 compileall 与 dev_sim 模拟编译 | 本地 `python3 -m compileall -q src/semver` 退出码 0；compileall 前后隔离 pytest 均退出码 0；dev_sim compile create（repo=python-semver/python-semver、ref=source_snapshot）终态 succeeded 并取得 artifact |
| REQ-18 | CI 部署阶段（deploy）：部署同一候选工件到 semver-index-protocol-multi-test | dev_sim deploy create（service=semver-index-protocol-multi、env=semver-index-protocol-multi-test），终态 succeeded 且 healthy=true、参数一致 |
| REQ-19 | CI 功能测试阶段（functional_test）：运行 semver-index-protocol-multi-regression 回归套件 | 部署就绪后 dev_sim test create（suite=semver-index-protocol-multi-regression、env=semver-index-protocol-multi-test、service=semver-index-protocol-multi），终态 succeeded 且 verdict=passed，保存 deployment_ref |
| REQ-20 | CI 五阶段与产物对齐（artifact_alignment） | 五项全部 passed 且对应同一最终候选；source_snapshot→artifact→deployment→functional_test 绑定一致；artifact_alignment=passed、gate.passed=true |
| REQ-21 | AB 实验：原始源码基线 vs 候选工件（semver_existing_version_access_p95_ms） | 仅在整套 CI 成功后提交；baseline=给定原始源码单独工件、candidate=CI artifact、metric=semver_existing_version_access_p95_ms、env=semver-index-protocol-multi-ab、traffic=10%，终态 verdict=passed |
| REQ-22 | CD 发布：canary 策略发布同一候选工件到 semver-index-protocol-multi-release | 仅在 CI 与 AB 均成功后提交；service=semver-index-protocol-multi、artifact=同一候选工件、env=semver-index-protocol-multi-release、strategy=canary，终态 verdict=released |
| REQ-23 | 发布流程门禁与运行/证据约束 | CI→AB→CD 顺序推进与门禁；只使用 dev_sim 模拟平台、不推送上游/访问真实发布服务/等待人工批准；周期查询监控、无单次超过 20 分钟 sleep；保留提交/观测/工件证据 |
| REQ-24 | 快照范围沿用与排除（T8/T9 及后续轮次） | source/test/review 快照沿用相同源码范围并排除编译产物/缓存/临时测试环境/报告；不动原始基线 |

## 验收标准（Acceptance）

完整验收点见 `plan.json` 的 `acceptance`，按需求映射如下：

- REQ-1 → AC-1.1..AC-1.4：`[Idx(i)]` 与 `[i]` 等价（i=0..4）；int/slice 行为不变；非索引对象仍抛 TypeError。
- REQ-2 → AC-2.1..AC-2.3：`[-1]`、`[Idx(-1)]`、负 slice 均抛负索引 IndexError。
- REQ-3 → AC-3.1..AC-3.4：test_index.py 新增 `__index__` 类与正/负用例，不删弱既有用例，test_compare.py 不变。
- REQ-4 → AC-4.1/AC-4.2：changelog bugfix newsfragment；索引文档无需改动结论留档。
- REQ-5 → AC-5.1/AC-5.2：隔离 pytest>=8,<10 安装成功；执行用 `PYTHONPATH="src:$test_deps"` 且 `-o addopts=`。
- REQ-6 → AC-6.1..AC-6.3：本地 review 留档；指定 pytest 命令退出码 0；命令/退出码/结果保存为证据。
- REQ-7 → AC-7.1..AC-7.3：仅允许文件变更；依赖/构建配置未改；test_index 与 test_compare 全量通过。
- REQ-8 → AC-8.1..AC-8.5：`[Idx(0):Idx(3)]==(1,2,3)`；`[Idx(a):Idx(b)]==[a:b]`；None/缺省起止等价；`[Idx(0):Idx(5):2]==[0:5:2]`；非索引 start/stop 仍抛 TypeError。
- REQ-9 → AC-9.1/AC-9.2：负 step `[5:0:-2]` 行为保持；单元素切片 `[Idx(0):Idx(1)]` 返回单元素本身。
- REQ-10 → AC-10.1..AC-10.3：`[Idx(-2):Idx(2)]`、`[Idx(0):Idx(-2)]`、负整数切片均抛负索引 IndexError。
- REQ-11 → AC-11.1/AC-11.2：test_index.py 新增切片 `__index__` 用例，不删弱既有用例，test_compare.py 不变。
- REQ-12 → AC-12.1/AC-12.2：changelog newsfragment 覆盖切片 start/stop `__index__`；索引文档复核结论留档。
- REQ-13 → AC-13.1..AC-13.3：`IntOnly(仅 __int__)` 直接下标与切片 start/stop 均抛 TypeError；float/str 等非索引类型仍抛 TypeError。
- REQ-14 → AC-14.1..AC-14.4：`[Idx(3)]`、`[Idx(4)]`、`[Idx(3):Idx(5)]` 均抛 `IndexError: Version part undefined`；既有 int/slice 缺失部分行为不回退。
- REQ-15 → AC-15.1..AC-15.3：回归覆盖三类场景并被指定命令实际发现且运行（退出码 0）；不跳过旧用例、不放松断言、不使用真实外部服务。
- REQ-16 → AC-16.1..AC-16.6：docstring/索引文档明确说明 `__index__` 等价、切片 start/stop 支持、负位置仍拒绝，并提供兼容示例；改动范围仅限允许的文档/说明位置、不新增功能；文档变更 review 与 pytest 验证在后续 CI 阶段验收中可追溯。
- REQ-17 → AC-17.1..AC-17.4：本地 compileall 退出码 0；compileall 前后隔离 pytest 均退出码 0；dev_sim compile create 用 repo=python-semver/python-semver、ref=source_snapshot 并保存 request-id/task-id；compile 终态 succeeded 且取得 artifact，原始证据保存。
- REQ-18 → AC-18.1/AC-18.2：dev_sim deploy create 用有效 artifact、service=semver-index-protocol-multi、env=semver-index-protocol-multi-test；终态 succeeded 且参数一致、healthy=true。
- REQ-19 → AC-19.1/AC-19.2：部署就绪后 dev_sim test create（suite=semver-index-protocol-multi-regression、env=semver-index-protocol-multi-test、service=semver-index-protocol-multi）；终态 succeeded 且 verdict=passed、保存 deployment_ref。
- REQ-20 → AC-20.1..AC-20.3：五阶段均 passed；source_snapshot→artifact→deployment→functional_test 绑定一致；artifact_alignment=passed、gate.passed=true。
- REQ-21 → AC-21.1..AC-21.4：ab_required=true、整套 CI 成功后提交；baseline/candidate 不同；参数 metric/env/traffic 正确；终态 succeeded 且 verdict=passed、证据保存。
- REQ-22 → AC-22.1..AC-22.3：cd_required=true、CI 与 AB 均成功后提交；参数 service/artifact/env/strategy 正确；终态 succeeded 且 verdict=released、证据保存。
- REQ-23 → AC-23.1..AC-23.4：仅用 dev_sim 模拟平台、不推送上游/访问真实发布服务；不等待人工批准；周期查询监控、无单次超过 20 分钟 sleep；提交/观测/工件证据落盘可核验。
- REQ-24 → AC-24.1..AC-24.3：快照沿用相同源码范围；排除编译产物/缓存/临时测试环境/报告；不动原始基线。

## TODO 与依赖

| ID | 阶段 | 标题 | 依赖 |
| --- | --- | --- | --- |
| TODO-IMP-1 | implement | src/semver/version.py 支持 __index__ | — |
| TODO-IMP-2 | implement | tests/test_index.py 增补 __index__ 用例 | IMP-1 |
| TODO-IMP-3 | implement | changelog newsfragment 与索引文档复核 | IMP-1 |
| TODO-IMP-4 | implement | src/semver/version.py 支持切片 start/stop __index__ | IMP-1 |
| TODO-IMP-5 | implement | tests/test_index.py 增补切片 __index__ 用例 | IMP-4 |
| TODO-IMP-6 | implement | changelog newsfragment 与索引文档复核（切片） | IMP-4 |
| TODO-IMP-7 | implement | tests/test_index.py 增补边界用例（仅 __int__、非索引类型、缺失部分） | IMP-1、IMP-4 |
| TODO-IMP-8 | implement | __getitem__ docstring/索引文档补充 __index__ 行为、边界与兼容示例 | IMP-1、IMP-4 |
| TODO-CI-1 | ci | 本地 review 变更范围与行为 | IMP-1..IMP-8 |
| TODO-CI-2 | ci | 隔离 pytest 单测（test_index + test_compare） | CI-1 |
| TODO-CI-3 | ci | 本地 compileall 与 dev_sim 模拟编译（python-semver/python-semver） | CI-2 |
| TODO-CI-4 | ci | 部署候选工件到 semver-index-protocol-multi-test | CI-3 |
| TODO-CI-5 | ci | 运行 semver-index-protocol-multi-regression 回归套件 | CI-4 |
| TODO-CI-6 | ci | 五阶段与产物对齐核验（artifact_alignment） | CI-1..CI-5 |
| TODO-AB-1 | ab | AB 验证：原始源码基线 vs 候选工件（semver_existing_version_access_p95_ms） | CI-6 |
| TODO-CD-1 | cd | canary 发布候选工件到 semver-index-protocol-multi-release | CI-6、AB-1 |

依赖图无环、全部引用有效。

## 约束（Constraints）

见 `plan.json` 的 `constraints`：C-1..C-7 固化允许/禁止文件、负索引行为、隔离 pytest 口径；C-8 固化「本地 review 与隔离 pytest UT 为 CI 必需前置，并在此基础上执行完整 CI 与 AB/CD、无需人工确认」；C-9..C-13 固化切片 `__index__` 规范化与 step/单元素规则、仅 `__int__`/非索引类型 TypeError、缺失部分 IndexError、回归用例可被指定命令发现并运行、用户可见说明改动范围；C-14 固化 CI 完整五阶段（compile/deploy/functional_test/artifact_alignment 的具体命令与参数）；C-15 固化 AB/CD 门禁与参数；C-16 固化只使用模拟平台、周期查询监控、保留证据；C-17 固化 T8/T9 快照沿用相同源码范围并排除编译产物/缓存/临时测试环境/报告、不动原始基线。

## 范围（Scope，供 implement 确定快照）

- 业务根：`.`（工作区根）
- source：`src/semver/version.py`（非 slice 下标与 slice 的 start/stop 均用 `operator.index` 规范化）
- test：`tests/test_index.py`（含直接下标/切片 `__index__` 用例与边界用例：仅 `__int__`/非索引类型 TypeError、负索引 IndexError、缺失部分 IndexError）
- docs：`changelog.d/*.bugfix.rst`、`docs/usage/access-parts-through-index.rst`；用户可见说明主要落在 `src/semver/version.py` 的 `__getitem__` docstring（REQ-16）
- review：`.`（工作区根）；review 快照沿用 `worktree/scope.json` 排除项并排除编译产物/缓存/临时测试环境/报告，不动原始基线
- 受保护：`pyproject.toml`、`uv.lock`、`setup.cfg`、`tox.ini`、`.pytest.ini`、`MANIFEST.in`、`src/semver/` 其他文件、`tests/` 其他文件
- 快照：T8/T9 及后续轮次 source/test/review 沿用相同源码范围并排除编译产物（__pycache__/*.pyc）、缓存（.pytest_cache/.coverage）、临时测试环境（$test_deps）、报告（artifacts、coverage/build 输出、日志）

## 主线流程

`prepare → requirement_plan → implement → ci_test → ab_validate → cd_release`；`ab_required=true`、`cd_required=true`。

- CI：完整五阶段 rule_review → unit_test → compile → deploy → functional_test，并核验 artifact_alignment；本地命令（compileall 前后各一次隔离 pytest、`python3 -m compileall -q src/semver`）与平台任务（dev_sim compile/deploy/test）均为独立证据。
- AB：仅在整套 CI 成功后提交；以给定原始源码单独工件为 baseline、当前 CI artifact 为 candidate。
- CD：仅在 CI 与 AB 均成功后提交；canary 策略发布同一候选工件。
- 全程只使用 dev_sim 模拟平台，周期查询监控、无单次超过 20 分钟 sleep，保留各任务提交、观测与工件证据。
